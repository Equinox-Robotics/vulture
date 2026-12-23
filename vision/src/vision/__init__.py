import cv2
import synthesis
import augmentation

def main():
    num_renderings = 5
    synthesis.render(amount = num_renderings)
    for i in range(num_renderings):
        for n, v in enumerate(augmentation.apply_multiple_augmentations(cv2.imread(f"output/in{i}.png"), num_variations=5)):
            cv2.imwrite(f"output/in{i}-{n}.png", v)
            print(f"output/in{i}-{n}.png")

if __name__ == "__main__":
    main()