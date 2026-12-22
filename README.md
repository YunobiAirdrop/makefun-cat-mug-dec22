# The Cat Clearly Did Not Knock Over That Mug

[![make.fun bounty](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22)
[![rank](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22/YunobiAirdrop/makefun-cat-mug-dec22/rank.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22)
[![reward](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22/YunobiAirdrop/makefun-cat-mug-dec22/reward.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22)

One square picture of a house cat sitting calmly beside a freshly
knocked-over coffee mug, wearing its most convincing innocent face.

The evidence says otherwise: a trail of coffee paw prints leads straight
from the puddle to the suspect, one raised paw is still dripping, the tail
tip is soaked, and there is a small coffee stain on the muzzle. The cat,
meanwhile, is looking pointedly up and away, brows raised, mouth flat.
Clearly it was never anywhere near that mug.

## How it works

`main.py` is a deterministic, stdlib-only procedural illustration. It draws
the warm kitchen scene (arched window, crooked picture frame, shelf of jars,
hanging plant), the orange tabby, the tipped teal mug and the spilled coffee
with hand-rolled shape primitives at 2x supersampling, downscales to
1024x1024 with a gentle vignette, and encodes the PNG by hand with `zlib`.
No third-party libraries, no randomness: every run is byte-identical.

## Run

```sh
python3 main.py   # writes /output/entry.png, or ./output/entry.png locally
```
