import os

import cv2
import synthesis
import augmentation
from tiler import Tiler
import time

def main():
    ping = time.perf_counter()
    renderings_per_scene = 8
    num_scenes = 8
    num_variations = 8
    for s in range(num_scenes):
        synthesis.render(amount = renderings_per_scene, id_start = s*renderings_per_scene)
    tiler = Tiler(data_shape=(3496, 4656, 3), tile_shape=(1024, 1024, 3), overlap=(200, 116, 0), channel_dimension=2)
    for image_number in range(num_renderings):
        image_input = cv2.imread(f"data/in{image_number}.png")
        image_target = cv2.imread(f"data/out{image_number}.png")
        for tile_number, tile in tiler(image_target):
            for augmentation_number in range(num_variations):
                cv2.imwrite(f"data/target/{image_number}-{augmentation_number}-{tile_number}.png", tile)
                print(f"data/target/{image_number}-{augmentation_number}-{tile_number}.png")
        for augmentation_number, augmented_image in enumerate(augmentation.apply_multiple_augmentations(image_input, num_variations=num_variations)):
            for tile_number, tile in tiler(augmented_image):
                cv2.imwrite(f"data/input/{image_number}-{augmentation_number}-{tile_number}.png", tile)
                print(f"data/input/{image_number}-{augmentation_number}-{tile_number}.png")


    print(time.perf_counter() - ping)


if __name__ == "__main__":
    main()
