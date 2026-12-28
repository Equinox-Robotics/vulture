import os

import cv2
import synthesis
import augmentation
from tiler import Tiler
import time
import multiprocessing as mp

def main():
    ping = time.perf_counter()
    renderings_per_scene = 12
    num_scenes = 12
    id_start = 64
    for folder in ("data/raw", "data/input", "data/target"):
        os.makedirs(folder, exist_ok=True)

    ctx = mp.get_context("spawn")
    for s in range(num_scenes):
        print(f"=== scene {s + 1}/{num_scenes} ===", flush=True)
        p = ctx.Process(target=synthesis.render, kwargs=dict(
            amount=renderings_per_scene, id_start=id_start + s * renderings_per_scene))
        p.start()
        p.join()
        if p.exitcode != 0:
            raise RuntimeError(f"Scene {s} failed with exit code {p.exitcode}")

    tiler = Tiler(data_shape=(3496, 4656, 3), tile_shape=(1024, 1024, 3),
                  overlap=(200, 116, 0), channel_dimension=2)
    for n in range(id_start, id_start + num_scenes * renderings_per_scene):
        image_input = cv2.imread(f"data/raw/in{n}.png")
        image_target = cv2.imread(f"data/raw/out{n}.png")
        assert image_input is not None and image_target is not None, f"Missing image {n}"

        targets = list(tiler(image_target))
        for a, augmented in enumerate(augmentation.apply_multiple_augmentations(image_input)):
            for t, tile in tiler(augmented):
                cv2.imwrite(f"data/input/{n}-{a}-{t}.png", tile)
            for t, tile in targets:
                cv2.imwrite(f"data/target/{n}-{a}-{t}.png", tile)
        print(f"Tiled image {n}")

    print(time.perf_counter() - ping)

if __name__ == "__main__":
    main()