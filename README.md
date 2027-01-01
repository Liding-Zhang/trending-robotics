# Trending Robotics

Discover open-source robotics projects gaining traction on GitHub. Explore recent releases, rising projects, and arXiv papers with code.

[**Open the dashboard**](https://liding-zhang.github.io/trending-robotics/) · [Suggest a repository](https://github.com/Liding-Zhang/trending-robotics/issues/new?template=project.yml) · [Download the data](docs/data.json)

![Trending Robotics dashboard](docs/assets/preview.webp)

## This week in robotics

2026-12-25 to 2026-12-31 UTC · **552 tracked repositories**

| Rank | Repository | Category | New stars in 7 days | Total stars |
| ---: | --- | --- | ---: | ---: |
| 1 | [MassLab-SII/WorldAAKit](https://github.com/MassLab-SII/WorldAAKit) | Robot Learning | +385 | 1,117 |
| 2 | [commaai/openpilot](https://github.com/commaai/openpilot) | Driving | +270 | 67,005 |
| 3 | [google-deepmind/mujoco](https://github.com/google-deepmind/mujoco) | Simulation | +255 | 19,495 |
| 4 | [wangyenjen/MimicNow](https://github.com/wangyenjen/MimicNow) | Humanoids | +244 | 391 |
| 5 | [PhyAgentOS/PhyAgentOS-core](https://github.com/PhyAgentOS/PhyAgentOS-core) | Robot Learning | +184 | 3,601 |
| 6 | [dyno-lang/dyno](https://github.com/dyno-lang/dyno) | Robotics | +178 | 173 |
| 7 | [huggingface/lerobot](https://github.com/huggingface/lerobot) | Robot Learning | +175 | 29,831 |
| 8 | [visnia-ai/snappy-and-harambot](https://github.com/visnia-ai/snappy-and-harambot) | Robot Learning | +172 | 209 |
| 9 | [AYproject/XIAO-Robot-Lab](https://github.com/AYproject/XIAO-Robot-Lab) | Planning & Control | +171 | 174 |
| 10 | [EvoPhys-AI/PhyStory](https://github.com/EvoPhys-AI/PhyStory) | Robot Learning | +159 | 164 |

[Download this week's report](docs/weekly.md) · [Share the weekly chart](docs/assets/weekly.png) · [Browse robotics papers with code](https://liding-zhang.github.io/trending-robotics/#papers)

## How the rankings work

The collector selects candidates from GitHub Search using robotics topics, research groups, and repository descriptions, then applies category and exclusion rules. The dashboard measures public GitHub star events from [GH Archive](https://www.gharchive.org/) through [ClickHouse's public dataset](https://clickhouse.com/docs/getting-started/example-datasets/github). Windows cover complete UTC days. The increase counts new star events and includes no adjustment for unstars. Total stars come from the GitHub repository metadata at collection time.

Rising projects are less than 180 days old as of the snapshot, have fewer than 1,000 total stars, and gained at least 10 stars in the latest seven days. Paper links come from GitHub URLs in abstracts in the [Robotics arXiv Digest](https://github.com/Liding-Zhang/robotics-arxiv-digest). Releases include public GitHub releases for tracked repositories in the latest 30 days.

## Run locally

```sh
python -m http.server 8000 --directory docs
```

Open [localhost:8000](http://localhost:8000). To refresh the bundled dataset, install the dependency and run the collector.

```sh
python -m pip install -r requirements.txt
python scripts/collect.py
```

GitHub Actions refreshes the data daily. For a public deployment, select **GitHub Actions** as the Pages source in the repository settings.
