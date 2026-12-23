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
    return cv2.GaussianBlur(img, (5, 5), 0)


def motion_blur_horizontal(img):
    """2. Horizontal motion blur (drone moving / yawing sideways)."""
    return cv2.filter2D(img, -1, _motion_kernel(15, 0))


def motion_blur_diagonal(img):
    """3. Diagonal motion blur at 45 degrees (combined pitch + roll movement)."""
    return cv2.filter2D(img, -1, _motion_kernel(15, 45))


def brighten(img):
    """4. Brighter (strong sunlight / overexposure)."""
    return cv2.convertScaleAbs(img, alpha=1.0, beta=50)


def darken(img):
    """5. Darker (dusk / shadow / underexposure)."""
    return cv2.convertScaleAbs(img, alpha=0.8, beta=-50)


def high_contrast(img):
    """6. Higher contrast."""
    return cv2.convertScaleAbs(img, alpha=1.5, beta=-40)


def gamma_correction(img, gamma=0.6):
    """7. Gamma shift (non-linear lighting change). <1 = brighter shadows."""
    table = np.array([((i / 255.0) ** gamma) * 255 for i in range(256)], np.uint8)
    return cv2.LUT(img, table)


def gaussian_noise(img, sigma=15):
    """8. Sensor noise (cheap camera / low light)."""
    noise = np.random.normal(0, sigma, img.shape)
    return _clip(img.astype(np.float32) + noise)


def haze(img, strength=0.35):
    """9. Fog / haze / atmospheric washout at altitude."""
    fog = np.full_like(img, 210)
    return cv2.addWeighted(img, 1 - strength, fog, strength, 0)


def color_shift(img):
    """10. Warm tint + higher saturation (different time of day / camera WB)."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] *= 1.4                      # saturation up
    img2 = cv2.cvtColor(_clip(hsv), cv2.COLOR_HSV2BGR).astype(np.float32)
    img2[..., 2] *= 1.10                    # more red
    img2[..., 0] *= 0.90                    # less blue
    return _clip(img2)


AUGMENTATIONS = [
    gaussian_blur, motion_blur_horizontal, motion_blur_diagonal,
    brighten, darken, high_contrast, gamma_correction,
    gaussian_noise, haze, color_shift,
]


# ---------- main ----------
def apply_augmentations(img, layers=1):
    if layers > 0:
        return apply_augmentations(random.choice(AUGMENTATIONS)(img), layers-1)
    return img

def apply_multiple_augmentations(img, num_variations=10):
    variations = []
    for _ in range(num_variations):
        layers = random.randint(1, 3)
        augmented_img = apply_augmentations(img.copy(), layers)
        variations.append(augmented_img)
    return variations


