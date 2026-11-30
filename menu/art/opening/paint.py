#!/usr/bin/env python3
"""Paints, for every layer of every painting, what the layers in front of it hide.

    python3 art/opening/paint.py [portcullis desert manor:0,1 ...]   (from the menu/ folder)

With no names it paints every layer of every painting; a name paints that painting's,
and a name with layer numbers only those (the cuts must not have changed since).

Needs torch, diffusers, transformers and scipy, and downloads two models the first
time: Stable Diffusion XL's inpainting model (diffusers/stable-diffusion-xl-1.0-
inpainting-0.1, about 7 GB, with madebyollin/sdxl-vae-fp16-fix) and Depth Anything V2
(as depth.py). It runs on Apple's GPU (mps) where there is one, else CUDA, else the
CPU; on an M2 Mac a plate takes about three minutes, a painting's four about 13.
diffusers 0.35 was used: later ones need huggingface_hub 1, which transformers 4.57
will not load with.

For layer k of a painting, everything nearer than layer k (and the hand and gun) is
taken out, and so is the world past the frame, and painted anew in two steps:
  - fill.py paints the hole from the painting's own pixels, in pixels three across.
    It knows nothing of what was there, so no outline of the arch or the spikes is
    left for the next step to draw something into, as the model alone did.
  - The inpainting model paints over that, told what the world looks like and kept
    to the same colours and layout (STRENGTH), so the stone it copied becomes the
    castle's walls carrying on, not a grey heap. It is shown the hole with its
    outline rounded off (ROUND), as the model takes the outline in too, and draws
    spikes into spike-shaped notches.
Depth Anything then says how far away each new pixel is, so what was painted in is
shared out among the layers by distance as the painting's own pixels are: the castle
wall carried on behind the arch goes with the castle, the sky with the sky. It writes,
to art/opening/plates/:
    <world>.json           the nearnesses the painting was cut at, which make.py cuts
                           at too, as what was painted in fits only those
    <world>-<k>.webp       the painting with that part painted anew, at 960 x 540 with
                           48 pixels more all round (the layers carry on past the frame)
    <world>-<k>-near.png   how near each pixel of it is, on the painting's own scale

They are kept, so make.py runs without any of this. Run it again for a painting that
changed, or after changing the cuts in layers.py, since they say what each plate
paints in. A run with the same seed on the same machine paints the same pictures.
"""
import json
import sys

import numpy as np
import torch
from scipy import ndimage
from diffusers import AutoencoderKL, DPMSolverMultistepScheduler, StableDiffusionXLInpaintPipeline
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForDepthEstimation

import fill
import layers

INPAINT = "diffusers/stable-diffusion-xl-1.0-inpainting-0.1"
VAE = "madebyollin/sdxl-vae-fp16-fix"
DEPTH = "depth-anything/Depth-Anything-V2-Large-hf"
WORK = (1024, 616)  # the inpainting model's working size, about layers.CANVAS's shape
STEPS = 24
# How far the model may stray from fill.py's start: more, and it invents. A layer that is
# nearly all painted in (a sky behind everything) gets up to the second.
STRENGTH = (0.55, 0.75)
# The model is shown its hole with the outline rounded off this much (pixels), as it
# draws into an outline what the outline looks like: spikes where spikes hung.
ROUND = 12
GUIDANCE = 7.0
SHRINK = 3  # fill.py works in pixels this many across
MARGIN = 2  # pixels of the layer's own kept from fill.py's sources round the hole
QUALITY = 92  # make.py turns these into pixel art again, so a little loss is lost again

STYLE = "detailed 16-bit pixel art, retro game background, crisp pixels, rich colours"
AVOID = ("hand, arm, fingers, glove, gun, weapon, person, people, figure, text, letters, "
         "watermark, signature, frame, border, blurry, smooth gradient, photo, "
         "photorealistic, 3d render, lowres")
NO_PLANTS = "grass, flowers, vines, plants, trees"

# What each world looks like with the things in front taken away ("all", or a layer by
# number), what else it must not have ("avoid"), and the least STRENGTH it is painted
# with ("strength").
WORLDS = {
    "portcullis": {
        "all": "a grey stone castle with towers and battlements at dawn, a wide wet "
               "cobblestone courtyard, lavender dawn sky with peach clouds",
        0: "a calm dawn sky, soft lavender and peach clouds, nothing else",
        "avoid": NO_PLANTS,
    },
    "desert": {
        "all": "egyptian desert with great pyramids and a ruined temple gate, blowing sand, "
               "a stone-paved road between low limestone block walls, blue sky with white "
               "clouds, bright sun",
        0: "egyptian desert, rolling sand dunes, pyramids far away, blue sky with white clouds",
        "avoid": NO_PLANTS,
    },
    "temple": {
        "all": "ancient golden temple interior, carved sandstone pillars with turquoise "
               "patterns, cracked stone tile floor, sunbeams through a broken doorway",
        "avoid": NO_PLANTS,
    },
    "jungle": {
        "all": "lush jungle, hanging vines with heart-shaped leaves, ferns, sunlit dirt "
               "path through the trees",
        0: "sunlit jungle clearing, tall trees, ferns and palms, a dirt path, warm light",
    },
    "forest": {
        "all": "dark moonlit forest at night, tall dark tree trunks, misty path, ferns, "
               "fallen leaves, moonlight beams, deep blue sky",
    },
    "manor": {
        "all": "haunted victorian hallway, purple damask wallpaper, dark wooden "
               "wainscoting, framed portraits, worn red carpet runner on a wooden floor, "
               "a gothic window with moonlight at the end",
        0: "a haunted victorian hallway, plain purple damask wallpaper, dark wooden "
           "wainscoting, a worn red carpet runner, a gothic window with moonlight at the end",
        1: "a heavy dark wooden door with carved rectangular panels, plain polished wood",
        "avoid": NO_PLANTS + ", curtain, drape, cloth, sleeve, tentacle, statue, sculpture, "
                             "hook, creature, monster",
    },
    "bulkhead": {
        "all": "sci-fi spaceship corridor, grey metal wall panels, pipes, blue ceiling "
               "lights, metal floor grating, red warning lights",
        "avoid": NO_PLANTS,
    },
    "fissure": {
        "all": "alien planet landscape, cracked purple rock ground, orange coral plants, "
               "glowing cyan crystals, a winding sandy path, a deep chasm with crystal walls, "
               "a ringed planet in a purple sky",
        "avoid": "waterfall, water, river, streaks, flat grey",
        "strength": 0.68,  # its last moments show what is behind the hand and gun
        0: "purple alien sky with pink clouds, a large ringed planet, distant purple "
           "mountains on the horizon",
    },
}


def device() -> str:
    if torch.backends.mps.is_available():
        return "mps"
    return "cuda" if torch.cuda.is_available() else "cpu"


def start(world: layers.World, layer: int, hole: np.ndarray, seed: int) -> np.ndarray:
    """fill.py's painting-in of `hole`, from this layer's own pixels and farther ones,
    in pixels SHRINK across."""
    source = (world.labels >= 0) & (world.labels <= layer) & ~layers.grow(hole, MARGIN)
    h, w = hole.shape
    small = world.rgb.reshape(h // SHRINK, SHRINK, w // SHRINK, SHRINK, 3).mean(axis=(1, 3))
    gap = hole.reshape(h // SHRINK, SHRINK, w // SHRINK, SHRINK).any(axis=(1, 3))
    allowed = source.reshape(h // SHRINK, SHRINK, w // SHRINK, SHRINK).all(axis=(1, 3))
    painted = fill.complete(small, gap, allowed, seed)
    painted = np.repeat(np.repeat(painted, SHRINK, 0), SHRINK, 1)
    return np.where(hole[..., None], painted, world.rgb)


class Painter:
    def __init__(self):
        where = device()
        kind = torch.float32 if where == "cpu" else torch.float16
        vae = AutoencoderKL.from_pretrained(VAE, torch_dtype=kind)
        self.pipe = StableDiffusionXLInpaintPipeline.from_pretrained(
            INPAINT, vae=vae, torch_dtype=kind, variant="fp16").to(where)
        self.pipe.scheduler = DPMSolverMultistepScheduler.from_config(
            self.pipe.scheduler.config, use_karras_sigmas=True)
        self.pipe.set_progress_bar_config(disable=True)
        self.depth_processor = AutoImageProcessor.from_pretrained(DEPTH)
        self.depth_model = AutoModelForDepthEstimation.from_pretrained(DEPTH).eval()

    def paint(self, rgb: np.ndarray, hole: np.ndarray, prompt: str, avoid: str, seed: int,
              least: float = 0.0) -> np.ndarray:
        """`rgb` (at layers.CANVAS, its hole already painted in by fill.py) with the
        hole painted over by the model."""
        image = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize(WORK, Image.LANCZOS)
        shown = hole | (ndimage.gaussian_filter(hole.astype(np.float64), ROUND) > 0.25)
        mask = Image.fromarray((shown * 255).astype(np.uint8)).resize(WORK, Image.NEAREST)
        share = float(np.clip((hole.mean() - 0.5) / 0.4, 0.0, 1.0))
        out = self.pipe(
            prompt=f"{STYLE}, {prompt}", negative_prompt=", ".join(filter(None, [AVOID, avoid])),
            image=image, mask_image=mask, width=WORK[0], height=WORK[1],
            strength=max(least, STRENGTH[0] + share * (STRENGTH[1] - STRENGTH[0])),
            guidance_scale=GUIDANCE, num_inference_steps=STEPS,
            generator=torch.Generator("cpu").manual_seed(seed),
        ).images[0]
        painted = np.asarray(out.resize(layers.CANVAS, Image.LANCZOS)).astype(np.float64)
        return np.where(hole[..., None], painted, rgb)

    def nearness(self, rgb: np.ndarray, near: np.ndarray, known: np.ndarray) -> np.ndarray:
        """How near each pixel of `rgb` is, put on the scale of `near` by matching the
        two where `known` (the pixels the painting and `rgb` share)."""
        image = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
        with torch.no_grad():
            out = self.depth_model(**self.depth_processor(images=image, return_tensors="pt"))
        guess = torch.nn.functional.interpolate(
            out.predicted_depth[:, None], size=layers.CANVAS[::-1], mode="bicubic", align_corners=False)
        guess = guess[0, 0].numpy().astype(np.float64)
        scale, shift = np.polyfit(guess[known], near[known], 1)
        return np.clip(guess * scale + shift, 0.0, 1.0)


def main() -> None:
    asked = {}
    for arg in sys.argv[1:]:
        key, _, which = arg.partition(":")
        asked[key] = [int(k) for k in which.split(",")] if which else None
    painter = Painter()
    layers.PLATES.mkdir(exist_ok=True)
    for index, key in enumerate(layers.NAMES):
        if asked and key not in asked:
            continue
        which = asked.get(key)
        if which is None:
            world = layers.World(key)
            world.cuts_path().write_text(json.dumps({"cuts": world.cuts}) + "\n")
        else:  # some layers again: the cuts they were painted for still stand
            world = layers.World(key, json.loads(layers.World.cuts_path_for(key).read_text())["cuts"])
        lines = WORLDS[key]
        for layer in range(world.count) if which is None else which:
            seed = 100 * index + layer
            hole = layers.painted_in(world.labels, world.gone, layer)
            plate = start(world, layer, hole, seed)
            plate = painter.paint(plate, hole, lines.get(layer, lines["all"]), lines.get("avoid", ""), seed,
                                  lines.get("strength", 0.0))
            near = painter.nearness(plate, world.near, ~hole)
            Image.fromarray(plate.astype(np.uint8)).save(world.plate_path(layer), quality=QUALITY)
            Image.fromarray((near * 255).astype(np.uint8)).save(world.plate_depth_path(layer), optimize=True)
            print("painted", key, layer, f"{hole.mean():.0%} of it", flush=True)


if __name__ == "__main__":
    main()
