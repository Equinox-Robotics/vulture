"""
Drone dataset augmenter: turns one PNG into 10 variations.
Usage:  python augment.py input.png [output_folder]
"""
import os
import random
import sys
import cv2
import numpy as np


# ---------- helpers ----------
def _clip(img):
    return np.clip(img, 0, 255).astype(np.uint8)


def _motion_kernel(length, angle):
    """Line-shaped kernel rotated to `angle` degrees (directional blur)."""
    k = np.zeros((length, length), np.float32)
    k[length // 2, :] = 1.0
    c = (length - 1) / 2
    M = cv2.getRotationMatrix2D((c, c), angle, 1.0)
    k = cv2.warpAffine(k, M, (length, length))
    return k / k.sum()


# ---------- 10 augmentation functions ----------
def gaussian_blur(img):
    """1. Light Gaussian blur (slightly out-of-focus camera)."""
    return cv2.GaussianBlur(img, (3, 3), 0)


def motion_blur_horizontal(img):
    """2. Horizontal motion blur (drone moving / yawing sideways)."""
    return cv2.filter2D(img, -1, _motion_kernel(4, 0))


def motion_blur_diagonal(img):
    """3. Diagonal motion blur at 45 degrees (combined pitch + roll movement)."""
    return cv2.filter2D(img, -1, _motion_kernel(4, 45))


def brighten(img):
    """4. Brighter (strong sunlight / overexposure)."""
    return cv2.convertScaleAbs(img, alpha=1.0, beta=50)


def darken(img):
    """5. Darker (dusk / shadow / underexposure)."""
    return cv2.convertScaleAbs(img, alpha=0.8, beta=-50)


def high_contrast(img):
    """6. Higher contrast."""
    return cv2.convertScaleAbs(img, alpha=1.5, beta=-40)


def gaussian_noise(img, sigma=8):
    """8. Sensor noise (cheap camera / low light)."""
    noise = np.random.normal(0, sigma, img.shape)
    return _clip(img.astype(np.float32) + noise)


def haze(img, strength=0.35):
    """9. Fog / haze / atmospheric washout at altitude."""
    fog = np.full_like(img, 210)
    return cv2.addWeighted(img, 1 - strength, fog, strength, 0)

def jpeg_compression(img, quality=80):
    """11. Compression artefacts (weak video downlink)."""
    _, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)

def warm_light(img):
    """12. Warm colour cast (golden hour)."""
    return _clip(img.astype(np.float32) * np.array([0.8, 1.0, 1.15], np.float32))


def cool_light(img):
    """13. Cool colour cast (overcast / blue hour)."""
    return _clip(img.astype(np.float32) * np.array([1.15, 1.0, 0.85], np.float32))


def desaturate(img, factor=0.4):
    """14. Washed-out colours (winter / cheap sensor)."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] *= factor
    return cv2.cvtColor(_clip(hsv), cv2.COLOR_HSV2BGR)


AUGMENTATIONS = [
    gaussian_blur, motion_blur_horizontal, motion_blur_diagonal,
    brighten, darken, high_contrast,
    gaussian_noise, haze, jpeg_compression, warm_light, cool_light, desaturate
]


def apply_multiple_augmentations(img, k=10):
    variations = []
    for augmentation in random.sample(AUGMENTATIONS, k=k):
        augmented_img = augmentation(img)
        variations.append(augmented_img)
    return variations


