# -*- coding: utf-8 -*-
"""
卡片智能检测、边缘提取、自动去背景与透视矫正核心模块
"""
import cv2
import numpy as np
from PIL import Image

CARD_W = 1000
CARD_H = 630

def order_points(pts):
    """
    将4个无序角点按顺序排列：[左上, 右上, 右下, 左下]
    """
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]  # Top-Left
    rect[2] = pts[np.argmax(s)]  # Bottom-Right

    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)] # Top-Right
    rect[3] = pts[np.argmax(diff)] # Bottom-Left
    return rect

def auto_detect_card_corners(img_np):
    """
    自动检测卡片的4个角点
    """
    h, w = img_np.shape[:2]
    gray = cv2.cvtColor(img_np, cv2.COLOR_RGB2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    
    # 多尺度边缘与阈值融合检测
    edges = cv2.Canny(blur, 30, 120)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
    
    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)
    
    min_area = w * h * 0.08  # 至少占画面 8% 面积
    for c in contours[:6]:
        area = cv2.contourArea(c)
        if area < min_area:
            continue
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.03 * peri, True)
        if len(approx) == 4:
            pts = approx.reshape(4, 2).astype("float32")
            return order_points(pts)
        
        # 若不是严格四边形，用最小外接旋转矩形
        rect = cv2.minAreaRect(c)
        box = cv2.boxPoints(rect)
        if area > min_area:
            return order_points(box.astype("float32"))

    # 兜底：返回图像居中 85% 区域作为默认角点
    pad_x = int(w * 0.08)
    pad_y = int(h * 0.12)
    default_pts = np.array([
        [pad_x, pad_y],
        [w - pad_x, pad_y],
        [w - pad_x, h - pad_y],
        [pad_x, h - pad_y]
    ], dtype="float32")
    return default_pts

def warp_card_perspective(img_np, corners, target_w=CARD_W, target_h=CARD_H):
    """
    根据4个角点进行透视矫正，拉直摆正并去除背景
    """
    src_pts = np.float32(corners)
    dst_pts = np.float32([[0, 0], [target_w, 0], [target_w, target_h], [0, target_h]])
    M = cv2.getPerspectiveTransform(src_pts, dst_pts)
    warped = cv2.warpPerspective(img_np, M, (target_w, target_h), flags=cv2.INTER_LANCZOS4)
    return warped

def auto_orient_card(card_img_np, text_angle=0):
    """
    根据 OCR 检测的方向角度将卡片旋转为正常横向阅读方向
    """
    if text_angle == 90:
        return cv2.rotate(card_img_np, cv2.ROTATE_90_CLOCKWISE)
    elif text_angle == 180:
        return cv2.rotate(card_img_np, cv2.ROTATE_180)
    elif text_angle == 270:
        return cv2.rotate(card_img_np, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return card_img_np
