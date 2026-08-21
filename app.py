# -*- coding: utf-8 -*-
"""
卡证智能识别与自动排版助手 - 桌面客户端
"""
import sys
import os
import cv2
import numpy as np
from PIL import Image

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QListWidget, QFileDialog,
    QProgressBar, QMessageBox, QGroupBox, QLineEdit
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QPixmap, QImage

from core.detector import auto_detect_card_corners, warp_card_perspective
from core.ocr_engine import run_ocr, analyze_card_type_and_info
from core.composer import compose_a4_pages

class BatchProcessWorker(QThread):
    progress = pyqtSignal(int, int, str)
    finished = pyqtSignal(list)

    def __init__(self, file_paths):
        super().__init__()
        self.file_paths = file_paths

    def run(self):
        results = []
        total = len(self.file_paths)
        for idx, fp in enumerate(self.file_paths):
            self.progress.emit(idx + 1, total, f"正在处理: {os.path.basename(fp)}")
            try:
                img_pil = Image.open(fp).convert('RGB')
                img_np = np.array(img_pil)

                # 自动检测角点与透视裁剪
                corners = auto_detect_card_corners(img_np)
                warped_np = warp_card_perspective(img_np, corners)
                warped_pil = Image.fromarray(warped_np)

                # OCR 识别
                ocr_items, _ = run_ocr(warped_np)
                info = analyze_card_type_and_info(ocr_items)

                info['file_path'] = fp
                info['corners'] = corners
                info['cropped_image'] = warped_pil
                info['original_image'] = img_pil
                results.append(info)
            except Exception as e:
                print(f"Error processing {fp}: {e}")
        self.finished.emit(results)


class CardScannerApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("卡证智能识别与自动排版助手 v1.0")
        self.resize(1260, 820)
        self.cards_data = []
        self.current_index = -1

        self.init_ui()
        self.apply_modern_theme()

    def init_ui(self):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout(main_widget)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(12)

        # 1. 左侧面板：导入列表与批处理
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)

        btn_import_files = QPushButton("➕ 添加卡片图片")
        btn_import_files.setFixedHeight(40)
        btn_import_files.clicked.connect(self.import_files)

        btn_import_folder = QPushButton("📁 导入整个文件夹")
        btn_import_folder.setFixedHeight(40)
        btn_import_folder.clicked.connect(self.import_folder)

        self.list_widget = QListWidget()
        self.list_widget.currentRowChanged.connect(self.on_card_selected)

        btn_process_all = QPushButton("⚡ 一键智能检测与识别")
        btn_process_all.setFixedHeight(44)
        btn_process_all.setStyleSheet("background-color: #2563EB; color: white; font-weight: bold; border-radius: 6px;")
        btn_process_all.clicked.connect(self.process_all_cards)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)

        left_layout.addWidget(btn_import_files)
        left_layout.addWidget(btn_import_folder)
        left_layout.addWidget(QLabel("已加载卡片列表:"))
        left_layout.addWidget(self.list_widget)
        left_layout.addWidget(self.progress_bar)
        left_layout.addWidget(btn_process_all)

        left_panel.setFixedWidth(280)

        # 2. 中间面板：裁剪与摆正后的大图预览 + 旋转微调
        mid_panel = QWidget()
        mid_layout = QVBoxLayout(mid_panel)
        mid_layout.setContentsMargins(0, 0, 0, 0)

        preview_header = QHBoxLayout()
        self.lbl_preview_title = QLabel("🖼️ 卡片无损去背景预览")
        self.lbl_preview_title.setStyleSheet("font-size: 15px; font-weight: bold;")

        btn_rot_left = QPushButton("↺ 逆时针90°")
        btn_rot_left.clicked.connect(lambda: self.rotate_current_card(270))
        btn_rot_right = QPushButton("↻ 顺时针90°")
        btn_rot_right.clicked.connect(lambda: self.rotate_current_card(90))

        preview_header.addWidget(self.lbl_preview_title)
        preview_header.addStretch()
        preview_header.addWidget(btn_rot_left)
        preview_header.addWidget(btn_rot_right)

        self.lbl_image_preview = QLabel("请在左侧添加并选择卡片")
        self.lbl_image_preview.setAlignment(Qt.AlignCenter)
        self.lbl_image_preview.setStyleSheet("background: #F3F4F6; border: 1px solid #E5E7EB; border-radius: 8px;")
        self.lbl_image_preview.setMinimumSize(480, 320)

        mid_layout.addLayout(preview_header)
        mid_layout.addWidget(self.lbl_image_preview, 1)

        # 3. 右侧面板：识别字段详情与导出控制
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)

        info_group = QGroupBox("📋 智能识别结果详情")
        info_layout = QVBoxLayout(info_group)

        self.edit_title = QLineEdit()
        self.edit_name = QLineEdit()
        self.edit_id_num = QLineEdit()
        self.edit_card_num = QLineEdit()
        self.edit_validity = QLineEdit()

        info_layout.addWidget(QLabel("卡证类型/标题:"))
        info_layout.addWidget(self.edit_title)
        info_layout.addWidget(QLabel("姓名/持卡人:"))
        info_layout.addWidget(self.edit_name)
        info_layout.addWidget(QLabel("身份证号码:"))
        info_layout.addWidget(self.edit_id_num)
        info_layout.addWidget(QLabel("银行卡号 / 证件编号:"))
        info_layout.addWidget(self.edit_card_num)
        info_layout.addWidget(QLabel("有效期限:"))
        info_layout.addWidget(self.edit_validity)

        btn_save_info = QPushButton("💾 保存修改信息")
        btn_save_info.clicked.connect(self.save_current_info)
        info_layout.addWidget(btn_save_info)
        info_layout.addStretch()

        # 导出操作区
        export_group = QGroupBox("🚀 合成与导出")
        export_layout = QVBoxLayout(export_group)

        btn_export_pdf = QPushButton("📑 导出为标准 A4 PDF 打印版")
        btn_export_pdf.setFixedHeight(38)
        btn_export_pdf.clicked.connect(self.export_a4_pdf)

        btn_export_composite = QPushButton("🖼️ 导出高清合成拼图 (JPG/PNG)")
        btn_export_composite.setFixedHeight(38)
        btn_export_composite.clicked.connect(self.export_composite_image)

        btn_export_crops = QPushButton("✂️ 批量导出无背景单张卡片")
        btn_export_crops.setFixedHeight(38)
        btn_export_crops.clicked.connect(self.export_single_crops)

        export_layout.addWidget(btn_export_pdf)
        export_layout.addWidget(btn_export_composite)
        export_layout.addWidget(btn_export_crops)

        right_layout.addWidget(info_group, 1)
        right_layout.addWidget(export_group)

        right_panel.setFixedWidth(320)

        # 组装整体布局
        main_layout.addWidget(left_panel)
        main_layout.addWidget(mid_panel, 1)
        main_layout.addWidget(right_panel)

    def apply_modern_theme(self):
        self.setStyleSheet("""
            QMainWindow { background-color: #FAFAFA; }
            QWidget { font-family: 'Microsoft YaHei', 'Segoe UI', sans-serif; font-size: 13px; }
            QPushButton {
                background-color: #FFFFFF;
                border: 1px solid #D1D5DB;
                border-radius: 6px;
                padding: 6px 12px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #F3F4F6;
                border-color: #9CA3AF;
            }
            QListWidget {
                background-color: #FFFFFF;
                border: 1px solid #E5E7EB;
                border-radius: 6px;
            }
            QListWidget::item {
                padding: 10px;
                border-bottom: 1px solid #F3F4F6;
            }
            QListWidget::item:selected {
                background-color: #EFF6FF;
                color: #1D4ED8;
                border-radius: 4px;
            }
            QGroupBox {
                font-weight: bold;
                border: 1px solid #E5E7EB;
                border-radius: 8px;
                margin-top: 8px;
                padding-top: 14px;
                background-color: #FFFFFF;
            }
            QLineEdit {
                border: 1px solid #D1D5DB;
                border-radius: 4px;
                padding: 6px;
                background-color: #F9FAFB;
            }
            QLineEdit:focus {
                border-color: #2563EB;
                background-color: #FFFFFF;
            }
        """)

    def import_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "选择卡片照片", "", "图片文件 (*.jpg *.jpeg *.png *.bmp *.webp)")
        if files:
            self.add_files(files)

    def import_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "选择卡片所在文件夹")
        if folder:
            files = [
                os.path.join(folder, f) for f in os.listdir(folder)
                if f.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.webp'))
            ]
            if files:
                self.add_files(files)
            else:
                QMessageBox.information(self, "提示", "该文件夹内未找到图片文件。")

    def add_files(self, file_paths):
        for fp in file_paths:
            if any(c['file_path'] == fp for c in self.cards_data):
                continue
            card_info = {
                'file_path': fp,
                'title': os.path.basename(fp),
                'person_name': '',
                'id_number': '',
                'card_number': '',
                'validity': '',
                'cropped_image': None,
                'original_image': None
            }
            self.cards_data.append(card_info)
            self.list_widget.addItem(f"📄 {os.path.basename(fp)}")

        if self.list_widget.count() > 0 and self.current_index == -1:
            self.list_widget.setCurrentRow(0)

    def on_card_selected(self, row):
        if 0 <= row < len(self.cards_data):
            self.current_index = row
            card = self.cards_data[row]

            # 更新表单
            self.edit_title.setText(card.get('title', ''))
            self.edit_name.setText(card.get('person_name', ''))
            self.edit_id_num.setText(card.get('id_number', ''))
            self.edit_card_num.setText(card.get('card_number', ''))
            self.edit_validity.setText(card.get('validity', ''))

            # 显示图像
            img = card.get('cropped_image')
            if img is None and os.path.exists(card['file_path']):
                img = Image.open(card['file_path'])

            if img:
                self.show_preview_image(img)

    def show_preview_image(self, pil_img):
        img_rgb = pil_img.convert('RGB')
        w, h = img_rgb.size
        bytes_per_line = 3 * w
        q_img = QImage(img_rgb.tobytes(), w, h, bytes_per_line, QImage.Format_RGB888)
        pix = QPixmap.fromImage(q_img)

        scaled_pix = pix.scaled(
            self.lbl_image_preview.width() - 20,
            self.lbl_image_preview.height() - 20,
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        self.lbl_image_preview.setPixmap(scaled_pix)

    def rotate_current_card(self, angle):
        if self.current_index < 0 or self.current_index >= len(self.cards_data):
            return
        card = self.cards_data[self.current_index]
        img = card.get('cropped_image')
        if img:
            card['cropped_image'] = img.rotate(-angle, expand=True)
            self.show_preview_image(card['cropped_image'])

    def save_current_info(self):
        if self.current_index < 0 or self.current_index >= len(self.cards_data):
            return
        card = self.cards_data[self.current_index]
        card['title'] = self.edit_title.text()
        card['person_name'] = self.edit_name.text()
        card['id_number'] = self.edit_id_num.text()
        card['card_number'] = self.edit_card_num.text()
        card['validity'] = self.edit_validity.text()

        self.list_widget.item(self.current_index).setText(f"✅ {card['title']}")
        QMessageBox.information(self, "成功", "卡片信息已更新！")

    def process_all_cards(self):
        if not self.cards_data:
            QMessageBox.warning(self, "提示", "请先添加卡片图片！")
            return

        file_paths = [c['file_path'] for c in self.cards_data]
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, len(file_paths))
        self.progress_bar.setValue(0)

        self.worker = BatchProcessWorker(file_paths)
        self.worker.progress.connect(self.on_process_progress)
        self.worker.finished.connect(self.on_process_finished)
        self.worker.start()

    def on_process_progress(self, current, total, text):
        self.progress_bar.setValue(current)
        self.statusBar().showMessage(text)

    def on_process_finished(self, results):
        self.progress_bar.setVisible(False)
        self.statusBar().showMessage("✅ 全部卡片智能检测与识别完成！", 5000)
        self.cards_data = results

        self.list_widget.clear()
        for c in self.cards_data:
            self.list_widget.addItem(f"✅ {c.get('title', '卡片')}")

        if self.cards_data:
            self.list_widget.setCurrentRow(0)

        QMessageBox.information(self, "完成", f"已成功完成 {len(results)} 张卡片的去背景裁剪与文字识别！")

    def export_a4_pdf(self):
        if not self.cards_data:
            QMessageBox.warning(self, "提示", "当前没有可导出的卡片数据！")
            return

        save_path, _ = QFileDialog.getSaveFileName(self, "保存 A4 PDF 文档", "卡证排版打印文档.pdf", "PDF 文件 (*.pdf)")
        if save_path:
            pages = compose_a4_pages(self.cards_data, title="卡证复印与归档文件")
            if pages:
                pages[0].save(save_path, "PDF", resolution=300.0, save_all=True, append_images=pages[1:])
                QMessageBox.information(self, "导出成功", f"A4 PDF 文件已成功保存至:\n{save_path}")

    def export_composite_image(self):
        if not self.cards_data:
            QMessageBox.warning(self, "提示", "当前没有可导出的卡片数据！")
            return

        save_path, _ = QFileDialog.getSaveFileName(self, "保存合成拼图", "卡证高清拼图.jpg", "图片文件 (*.jpg *.png)")
        if save_path:
            pages = compose_a4_pages(self.cards_data, title="卡证高清拼图")
            if pages:
                pages[0].save(save_path, quality=95)
                QMessageBox.information(self, "导出成功", f"合成图片已成功保存至:\n{save_path}")

    def export_single_crops(self):
        if not self.cards_data:
            QMessageBox.warning(self, "提示", "当前没有可导出的卡片数据！")
            return

        folder = QFileDialog.getExistingDirectory(self, "选择保存独立卡片的文件夹")
        if folder:
            count = 0
            for idx, c in enumerate(self.cards_data, 1):
                img = c.get('cropped_image')
                if img:
                    name_tag = c.get('title', f'card_{idx}').replace('/', '_').replace('\\', '_')
                    out_path = os.path.join(folder, f"{idx:02d}_{name_tag}.png")
                    img.save(out_path, "PNG")
                    count += 1
            QMessageBox.information(self, "导出成功", f"已成功导出 {count} 张独立去背景高清卡片至:\n{folder}")


def main():
    app = QApplication(sys.argv)
    window = CardScannerApp()
    window.show()
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()
