import os
import subprocess
import sys
import time

RENDERINGS_PER_SCENE = 8
NUM_SCENES = 12
ID_START = 0
NUM_AUGMENTATIONS = 4

def render_scene(s):
    import synthesis      # imports bpy, so only the child process does this
    synthesis.render(amount=RENDERINGS_PER_SCENE,
                     id_start=ID_START + s * RENDERINGS_PER_SCENE)


def main():
    import cv2
    import augmentation
    from tiler import Tiler

    ping = time.perf_counter()
    for folder in ("data/raw", "data/input", "data/target"):
        os.makedirs(folder, exist_ok=True)

    for s in range(NUM_SCENES):
        print(f"=== scene {s + 1}/{NUM_SCENES} ===", flush=True)
        subprocess.run([sys.executable, __file__, str(s)], check=True)

    tiler = Tiler(data_shape=(3496, 4656, 3), tile_shape=(1024, 1024, 3),
                  overlap=(200, 116, 0), channel_dimension=2)
    for n in range(ID_START, ID_START + NUM_SCENES * RENDERINGS_PER_SCENE):
        image_input = cv2.imread(f"data/raw/in{n}.png")
        image_target = cv2.imread(f"data/raw/out{n}.png")
        assert image_input is not None and image_target is not None, f"Missing image {n}"

        targets = list(tiler(image_target))
        for a, augmented in enumerate(augmentation.apply_multiple_augmentations(image_input, k=NUM_AUGMENTATIONS)):
            for t, tile in tiler(augmented):
                cv2.imwrite(f"data/input/{n}-{a}-{t}.png", tile)
            for t, tile in targets:
                cv2.imwrite(f"data/target/{n}-{a}-{t}.png", tile)
        print(f"Tiled image {n}", flush=True)

    print(time.perf_counter() - ping)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        render_scene(int(sys.argv[1]))
    else:
        main()
