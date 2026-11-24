#!/usr/bin/env python3
"""Cuts the hand and the gun out of each painting in gen-images/, as masks.

    python3 art/opening/cut.py          (from the menu/ folder)

Needs torch and transformers, and downloads Meta's SAM (facebook/sam-vit-large, 1.2 GB)
the first time. The masks it writes to art/opening/masks/ are kept, so make.py runs
without any of that. Run this again only after changing a painting or the points below.

Each painting is cut with points clicked on it by hand: the points marked + are on the
hand (or gun), the points marked - are on what is behind it.
"""
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from transformers import SamModel, SamProcessor

HERE = Path(__file__).resolve().parent
PAINTINGS = HERE.parent.parent.parent / "gen-images"
MASKS = HERE / "masks"

# Painting file, then points in its own pixels (1672 x 941): hand +, hand -, gun +, gun -.
CUTS = {
    "Dawn Run Under the Portcullis-1": (
        [(420, 330), (580, 200), (610, 350), (200, 560), (60, 800)],
        [(950, 400), (60, 300), (180, 290), (460, 540), (700, 180)],
        [(1500, 870), (1400, 850), (1620, 900)],
        [(1500, 650), (1250, 850)],
    ),
    "Sandstorm sprint to the pyramids-2": (
        [(250, 230), (520, 190), (120, 400), (40, 600), (420, 300)],
        [(300, 650), (700, 350), (180, 120), (520, 420)],
        [(1480, 860), (1400, 800), (1620, 900)],
        [(1450, 650), (1250, 870)],
    ),
    "Sunlit Temple Vault-1": (
        [(330, 600), (480, 520), (540, 740), (150, 780), (50, 880)],
        [(700, 700), (300, 400), (1000, 820), (250, 470), (650, 560)],
        [(1460, 850), (1400, 780), (1620, 900)],
        [(1450, 650), (1250, 870)],
    ),
    "Reaching Hand at the Vine Curtain": (
        [(420, 500), (600, 360), (150, 800), (50, 900), (640, 640)],
        [(800, 300), (100, 300), (500, 850), (300, 400), (760, 520)],
        [(1430, 840), (1380, 760), (1620, 900)],
        [(1450, 600), (1200, 870)],
    ),
    "Duck Beneath the Moonlit Trunk": (
        [(420, 530), (580, 420), (590, 580), (150, 760), (50, 900)],
        [(800, 350), (100, 550), (420, 820), (300, 420), (700, 560)],
        [(1430, 840), (1380, 760), (1620, 900)],
        [(1450, 620), (1200, 870)],
    ),
    "Pushing Into the Haunted Victorian Hall-2": (
        [(430, 480), (550, 340), (640, 640), (150, 780), (50, 900)],
        [(200, 200), (800, 400), (690, 600), (250, 350), (480, 760)],
        [(1420, 820), (1380, 740), (1620, 900)],
        [(1450, 600), (1200, 870)],
    ),
    "Sprinting Through a Closing Bulkhead-2": (
        [(530, 500), (680, 340), (200, 780), (50, 900), (700, 620)],
        [(300, 300), (950, 500), (560, 760), (760, 450)],
        [(1440, 850), (1360, 760), (1620, 900)],
        [(1450, 600), (1200, 870)],
    ),
    "Pixel Leap Across an Alien Fissure-1": (
        [(420, 620), (560, 480), (150, 850), (60, 930), (580, 740)],
        [(800, 600), (200, 450), (650, 820), (480, 420)],
        [(1430, 850), (1360, 760), (1620, 900)],
        [(1450, 600), (1200, 870)],
    ),
}


def cut(model, processor, image: Image.Image, plus, minus) -> np.ndarray:
    points = [[list(p) for p in plus + minus]]
    labels = [[1] * len(plus) + [0] * len(minus)]
    inputs = processor(image, input_points=[points], input_labels=[labels], return_tensors="pt")
    with torch.no_grad():
        out = model(**inputs, multimask_output=False)
    masks = processor.image_processor.post_process_masks(
        out.pred_masks, inputs["original_sizes"], inputs["reshaped_input_sizes"])
    return masks[0][0][0].numpy()


def main() -> None:
    only = sys.argv[1:]
    model = SamModel.from_pretrained("facebook/sam-vit-large").eval()
    processor = SamProcessor.from_pretrained("facebook/sam-vit-large")
    MASKS.mkdir(exist_ok=True)
    for name, (hand_plus, hand_minus, gun_plus, gun_minus) in CUTS.items():
        if only and not any(o in name for o in only):
            continue
        image = Image.open(PAINTINGS / f"{name}.png").convert("RGB")
        for part, plus, minus in (("hand", hand_plus, hand_minus), ("gun", gun_plus, gun_minus)):
            mask = cut(model, processor, image, plus, minus)
            Image.fromarray((mask * 255).astype(np.uint8)).save(MASKS / f"{name} {part}.png")
        print("cut", name)


if __name__ == "__main__":
    main()
