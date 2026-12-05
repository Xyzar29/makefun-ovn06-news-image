# The World Today — Sunday 6 December 2026

[![competition](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/xyzar29/makefun-ovn06-news-image/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/xyzar29/makefun-ovn06-news-image/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)

A program that writes one newspaper front page summing up the world news of
Sunday 6 December 2026 (UTC): a lead story on the Abu Dhabi Grand Prix season
finale, 23 more sourced stories across world, sport, business and culture, a
UTC timeline of the day, and a clearly labelled background strip for stories
from earlier days. Every story on the page is dated 6 December 2026 and names
its source; the page carries an explicit date-check line.

## Run it

```sh
python3 main.py
```

Writes `entry.png` (1024x1024, under 1 MiB) to `/output` (or
`$MAKEFUN_OUTPUT_DIR` when set). Pure standard library — no third-party
packages, no network. Text is rendered from bitmap glyphs in `font_data.py`,
area-sampled to each size at run time.

## Entry

Built for the make.fun bounty
[Today's News in One Image: sum up Sunday 6 December 2026](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1).
