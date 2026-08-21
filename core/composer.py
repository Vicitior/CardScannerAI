# -*- coding: utf-8 -*-
"""
卡证智能配对与 A4 / 网格高清自动排版合成引擎
"""
import os
import math
from PIL import Image, ImageDraw, ImageFont

def get_chinese_font(size=36):
    font_paths = [
        "C:/Windows/Fonts/msyh.ttc",    # 微软雅黑
        "C:/Windows/Fonts/msyhbd.ttc",  # 微软雅黑粗体
        "C:/Windows/Fonts/simsun.ttc",  # 宋体
        "C:/Windows/Fonts/simhei.ttf",  # 黑体
    ]
    for fp in font_paths:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()

def compose_a4_pages(processed_cards, title="卡证复印与归档文件"):
    """
    将处理好的卡片列表（包含裁剪图与识别信息）自动排版到 A4 页面上（300 DPI: 2480 x 3508）
    支持自动多页分页
    """
    PAGE_W = 2480
    PAGE_H = 3508
    CARD_W = 1000
    CARD_H = 630
    
    font_header = get_chinese_font(52)
    font_title = get_chinese_font(42)
    font_text = get_chinese_font(32)
    font_sub = get_chinese_font(28)
    
    # 按照每页 3 行 x 2 列（最多 6 张卡片）排版
    cards_per_page = 6
    total_cards = len(processed_cards)
    total_pages = max(1, math.ceil(total_cards / cards_per_page))
    
    pages = []
    
    col1_x = 160
    col2_x = 1320
    row_ys = [300, 1340, 2380] # 3 行卡片的 Y 坐标
    
    for page_idx in range(total_pages):
        page = Image.new('RGB', (PAGE_W, PAGE_H), (255, 255, 255))
        draw = ImageDraw.Draw(page)
        
        # 绘制顶部标题与页眉
        draw.text((PAGE_W // 2, 90), title, fill=(20, 20, 20), font=font_header, anchor="mm")
        draw.line([(160, 160), (PAGE_W - 160, 160)], fill=(200, 200, 200), width=2)
        
        # 绘制页脚页码
        footer_text = f"第 {page_idx + 1} 页 / 共 {total_pages} 页  •  卡证智能识别助手导出"
        draw.text((PAGE_W // 2, PAGE_H - 90), footer_text, fill=(130, 130, 130), font=font_sub, anchor="mm")
        
        # 填充当前页卡片
        start_i = page_idx * cards_per_page
        end_i = min(start_i + cards_per_page, total_cards)
        
        for slot_idx, card_i in enumerate(range(start_i, end_i)):
            card_info = processed_cards[card_i]
            img_card = card_info['cropped_image'].resize((CARD_W, CARD_H), Image.LANCZOS)
            
            row = slot_idx // 2
            col = slot_idx % 2
            
            cur_x = col1_x if col == 0 else col2_x
            cur_y = row_ys[row]
            
            # 绘制卡片说明标签
            tag = card_info.get('title', f'卡片 #{card_i + 1}')
            draw.text((cur_x + 10, cur_y - 60), f"【{tag}】", fill=(40, 40, 40), font=font_title)
            
            # 贴入卡片
            page.paste(img_card, (cur_x, cur_y))
            
            # 绘制精致浅色边框
            draw.rectangle([cur_x - 1, cur_y - 1, cur_x + CARD_W + 1, cur_y + CARD_H + 1], outline=(210, 210, 210), width=2)
            
            # 卡片下方如果有识别到的关键文字信息，附加上去
            extra_notes = []
            if card_info.get('id_number'):
                extra_notes.append(f"身份证号: {card_info['id_number']}")
            if card_info.get('card_number'):
                extra_notes.append(f"卡号: {card_info['card_number']}")
            if card_info.get('validity'):
                extra_notes.append(f"有效期限: {card_info['validity']}")
                
            if extra_notes:
                note_str = " | ".join(extra_notes)
                draw.text((cur_x + 10, cur_y + CARD_H + 15), note_str, fill=(90, 90, 90), font=font_sub)
                
        pages.append(page)
        
    return pages
