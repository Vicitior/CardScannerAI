# -*- coding: utf-8 -*-
"""
卡证智能 OCR 识别与结构化信息提取模块
"""
import re
import cv2
import numpy as np
from PIL import Image

try:
    from rapidocr_onnxruntime import RapidOCR
    _OCR_ENGINE = RapidOCR()
except Exception as e:
    _OCR_ENGINE = None

def run_ocr(img_input):
    """
    对图像进行 OCR 识别，返回识别文本行列表与检测框
    img_input: 可以是文件路径，也可以是 numpy 数组 (BGR/RGB)
    """
    if _OCR_ENGINE is None:
        return [], 0
    try:
        result, elapse = _OCR_ENGINE(img_input)
        if not result:
            return [], 0
        items = []
        for res in result:
            box = res[0]
            text = res[1].strip()
            score = float(res[2])
            items.append({'box': box, 'text': text, 'score': score})
        return items, elapse
    except Exception as e:
        print(f"OCR Error: {e}")
        return [], 0

def analyze_card_type_and_info(ocr_items):
    """
    智能分析卡片类型并提取关键结构化信息：
    - 身份证人像面（正面）：提取 姓名、性别、民族、出生、住址、公民身份号码
    - 身份证国徽面（反面）：提取 签发机关、有效期限
    - 银行卡正面：提取 银行名称、卡号、有效期、卡种（借记卡/信用卡）
    - 银行卡背面：提取 签名栏、客服电话
    - 其他卡证
    """
    all_text = " ".join([item['text'] for item in ocr_items])
    raw_lines = [item['text'] for item in ocr_items]
    
    info = {
        'card_type': '未知卡证',
        'sub_type': '',
        'title': '卡片',
        'person_name': '',
        'id_number': '',
        'bank_name': '',
        'card_number': '',
        'validity': '',
        'address': '',
        'raw_text': all_text
    }

    # 1. 身份证判断
    id_pattern = re.compile(r'(\d{17}[\dXx]|\d{15})')
    id_match = id_pattern.search(all_text.replace(" ", ""))
    
    if "居民身份证" in all_text or "公民身份号码" in all_text or id_match or "签发机关" in all_text:
        info['card_type'] = '身份证'
        
        # 判断是人像面还是国徽面
        if "签发机关" in all_text or "有效期限" in all_text:
            info['sub_type'] = '国徽面(反面)'
            info['title'] = '身份证反面'
            # 提取有效期限
            valid_match = re.search(r'(\d{4}\.\d{2}\.\d{2}\s*-\s*(\d{4}\.\d{2}\.\d{2}|长期))', all_text)
            if valid_match:
                info['validity'] = valid_match.group(1).replace(" ", "")
        else:
            info['sub_type'] = '人像面(正面)'
            info['title'] = '身份证正面'
            if id_match:
                info['id_number'] = id_match.group(1)
            
            # 提取姓名
            for idx, line in enumerate(raw_lines):
                if "姓名" in line:
                    name_part = line.replace("姓名", "").strip()
                    if name_part:
                        info['person_name'] = name_part
                    elif idx + 1 < len(raw_lines):
                        info['person_name'] = raw_lines[idx + 1].strip()
                    break
            
            # 如果没找到姓名，但有第一行简短文字
            if not info['person_name'] and len(raw_lines) > 0:
                first = raw_lines[0].strip()
                if 2 <= len(first) <= 4 and not any(c.isdigit() for c in first):
                    info['person_name'] = first
                    
            if info['person_name']:
                info['title'] = f"{info['person_name']} 身份证正面"
                
    # 2. 银行卡判断
    elif "银行" in all_text or "借记卡" in all_text or "信用卡" in all_text or "UnionPay" in all_text or "银联" in all_text or "AUTHORIZED" in all_text:
        info['card_type'] = '银行卡'
        
        # 提取银行名称
        for line in raw_lines:
            if "银行" in line or "商行" in line or "信用社" in line:
                info['bank_name'] = line.strip()
                break
                
        # 提取银行卡号 (16-19位纯数字)
        digits_str = re.sub(r'\D', '', all_text)
        card_matches = re.findall(r'\b62\d{14,17}\b|\b\d{16,19}\b', digits_str)
        if card_matches:
            info['card_number'] = card_matches[0]
            
        if "签名" in all_text or "AUTHORIZED" in all_text or "客服" in all_text:
            info['sub_type'] = '背面'
            info['title'] = f"{info['bank_name'] or '银行卡'} 背面"
        else:
            info['sub_type'] = '正面'
            info['title'] = f"{info['bank_name'] or '银行卡'} 正面"
            
    else:
        # 其他类型卡片
        if len(raw_lines) > 0:
            info['title'] = raw_lines[0][:15]
            
    return info
