# -*- coding: utf-8 -*-
"""
卡证智能识别与自动排版助手 - 快速无界面批量处理版 (CLI / 拖拽即处理)
"""
import os
import sys
import argparse
import numpy as np
from PIL import Image

from core.detector import auto_detect_card_corners, warp_card_perspective
from core.ocr_engine import run_ocr, analyze_card_type_and_info
from core.composer import compose_a4_pages

def process_images(image_paths, output_dir=None):
    if not image_paths:
        print("❌ 未找到待处理的图片！")
        return

    if output_dir is None:
        output_dir = os.path.dirname(image_paths[0])
    os.makedirs(output_dir, exist_ok=True)

    print(f"🚀 开始批量处理 {len(image_paths)} 张卡证图片...")
    results = []

    for idx, fp in enumerate(image_paths, 1):
        filename = os.path.basename(fp)
        print(f"[{idx}/{len(image_paths)}] 正在处理: {filename} ... ", end="", flush=True)
        try:
            img_pil = Image.open(fp).convert('RGB')
            img_np = np.array(img_pil)

            # 1. 自动边缘检测与透视去背景
            corners = auto_detect_card_corners(img_np)
            warped_np = warp_card_perspective(img_np, corners)
            warped_pil = Image.fromarray(warped_np)

            # 2. 离线高速 OCR 识别
            ocr_items, _ = run_ocr(warped_np)
            info = analyze_card_type_and_info(ocr_items)

            info['file_path'] = fp
            info['cropped_image'] = warped_pil
            results.append(info)
            print(f"✅ 完成 -> 识别为: 【{info.get('title', '卡片')}】")
        except Exception as e:
            print(f"❌ 失败: {e}")

    if not results:
        print("❌ 没有成功处理的卡片！")
        return

    print("\n📦 正在自动排版与生成导出文件...")

    # 1. 导出标准 A4 PDF
    pdf_path = os.path.join(output_dir, "卡证智能排版合集_A4.pdf")
    pages = compose_a4_pages(results, title="卡证复印与归档文件")
    if pages:
        pages[0].save(pdf_path, "PDF", resolution=300.0, save_all=True, append_images=pages[1:])
        print(f"  📄 A4 PDF 打印版: {pdf_path}")

    # 2. 导出高清合成图 JPG
    jpg_path = os.path.join(output_dir, "卡证智能排版合集.jpg")
    if pages:
        pages[0].save(jpg_path, "JPEG", quality=95)
        print(f"  🖼️ 高清合成大图: {jpg_path}")

    # 3. 导出每张独立无背景切图
    crops_dir = os.path.join(output_dir, "独立裁剪卡片")
    os.makedirs(crops_dir, exist_ok=True)
    for idx, c in enumerate(results, 1):
        tag = c.get('title', f'card_{idx}').replace('/', '_').replace('\\', '_')
        crop_path = os.path.join(crops_dir, f"{idx:02d}_{tag}.png")
        c['cropped_image'].save(crop_path, "PNG")
    print(f"  ✂️ 独立无背景卡片目录: {crops_dir}")

    # 4. 导出结构化识别信息 CSV
    csv_path = os.path.join(output_dir, "卡证识别信息表.csv")
    with open(csv_path, 'w', encoding='utf-8-sig') as f:
        f.write("序号,原文件名,卡证类型/标题,持卡人姓名,身份证号,银行卡号,有效期限\n")
        for idx, c in enumerate(results, 1):
            f.write(f"{idx},{os.path.basename(c['file_path'])},{c.get('title','')},{c.get('person_name','')},"
                    f"{c.get('id_number','')},{c.get('card_number','')},{c.get('validity','')}\n")
    print(f"  📊 结构化识别信息表格: {csv_path}")

    print("\n🎉 全部处理完成！已自动为您打开输出文件夹。")
    os.startfile(output_dir)

def main():
    if len(sys.argv) > 1:
        # 支持拖拽文件或文件夹到脚本上
        inputs = sys.argv[1:]
        img_files = []
        for p in inputs:
            if os.path.isdir(p):
                for f in os.listdir(p):
                    if f.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.webp')):
                        img_files.append(os.path.join(p, f))
            elif os.path.isfile(p) and p.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.webp')):
                img_files.append(p)
        if img_files:
            process_images(img_files)
        else:
            print("未找到有效图片！")
    else:
        # 默认处理桌面新建文件夹 (10) 或提示用户
        default_dir = r"C:\Users\Vicitior\Desktop\新建文件夹 (10)"
        if os.path.exists(default_dir):
            img_files = [
                os.path.join(default_dir, f) for f in os.listdir(default_dir)
                if f.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.webp'))
            ]
            process_images(img_files, default_dir)
        else:
            print("提示: 可将图片文件或文件夹直接拖拽到本脚本/图标上运行！")

if __name__ == '__main__':
    main()
