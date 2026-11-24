#!/usr/bin/env python3
"""Guesses how far away everything in each painting is, for the opening's parallax.

    python3 art/opening/depth.py        (from the menu/ folder)

Needs torch and transformers, and downloads Depth Anything V2 (depth-anything/
Depth-Anything-V2-Large-hf, 1.3 GB) the first time. It writes one map per painting to
art/opening/depth/, as 16-bit greyscale at 960 x 540: black is the farthest thing in the
painting, white the nearest. They are kept, so make.py runs without any of this; run it
again only after changing a painting.
"""
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForDepthEstimation

HERE = Path(__file__).resolve().parent
PAINTINGS = HERE.parent.parent.parent / "gen-images"
OUT = HERE / "depth"
MODEL = "depth-anything/Depth-Anything-V2-Large-hf"
SIZE = (960, 540)


def main() -> None:
    processor = AutoImageProcessor.from_pretrained(MODEL)
    model = AutoModelForDepthEstimation.from_pretrained(MODEL).eval()
    OUT.mkdir(exist_ok=True)
    for path in sorted(PAINTINGS.glob("*.png")):
        image = Image.open(path).convert("RGB")
        with torch.no_grad():
            out = model(**processor(images=image, return_tensors="pt"))
        # The model gives nearness (bigger is closer), at its own working size.
        near = torch.nn.functional.interpolate(
            out.predicted_depth[:, None], size=SIZE[::-1], mode="bicubic", align_corners=False)
        near = near[0, 0].numpy()
        low, high = np.percentile(near, [1, 99.5])
        near = np.clip((near - low) / (high - low), 0.0, 1.0)
        Image.fromarray((near * 65535).astype(np.uint16)).save(OUT / f"{path.stem}.png")
        print("depth", path.stem)


if __name__ == "__main__":
    main()
