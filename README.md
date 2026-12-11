# One Image: The Fridge at 3 A.M.

[![One Image: The Fridge at 3 A.M.](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![Rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/epanpai/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![Reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/epanpai/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

Entry for the [One Image: The Fridge at 3 A.M.](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d) bounty on make.fun.

## The entry

One 1024×1024 PNG: the fridge door has just opened at 3:00 and caught the
cake mid-bite — fork in hand, a slice of itself on the fork, chocolate
round its mouth, eyes locked on you — while the milk in its nightcap, the
pickles, the egg, the cheese, the leftovers and the carrot all freeze
and stare. One frame, one joke, no words carrying it.

## How it works

`main.py` (Python 3, standard library only) draws the scene with a small
supersampling rasteriser (2×, box downsample) and a hand-rolled PNG
encoder, then writes `/output/entry.png`. Deterministic, no network, no
secrets, no randomness. Output is 1024×1024 and well under the 1 MiB cap.

Run locally:

```sh
mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
```
