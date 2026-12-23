from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from bs4 import BeautifulSoup
import requests
import json

IDs = ["2612.04330","2611.16213","2605.25371","2612.00289","2612.00969","1109.2885"]
titles = ["RAPPIDS Rectangular Pyramid Partitioning using Integrated Depth Sensors",
          "Efficient Depth Buffer Compression", "Hierarchical Z-Buffer Visibility",
          "A benchmark for the evaluation of RGB-D SLAM systems",
          "High-Resolution Stereo Datasets with Subpixel-Accurate Ground Truth",
          "A Multi-View Stereo Benchmark with High-Resolution Images and Multi-Camera Videos",
          "MuJoCo A physics engine for model-based control"]

def fetch(key):
    for _ in range(2):
        try:
            if key == "10.2312/hpg.20161189":
                url = "https://doi.org/"+key
                r = requests.get(url,timeout=18)
                r.raise_for_status()
                out = dict(url=url,title=BeautifulSoup(r.content,"html.parser").title.get_text(strip=True))
            elif key in IDs:
                url = "https://arxiv.org/abs/"+key
                r = requests.get(url, timeout=18)
                r.raise_for_status()
                page = BeautifulSoup(r.content, "html.parser")
                out = dict(url=url, title=page.select_one("h1.title").get_text(strip=True),
                           author=page.select_one(".authors").get_text(strip=True).split(",")[0],
                           date=page.select_one(".dateline").get_text(strip=True))
            else:
                r = requests.get("https://api.crossref.org/works", params={"query.title":key,"rows":1}, timeout=18)
                r.raise_for_status()
                item = r.json()["message"]["items"][0]
                out = dict(url=item["URL"], title=item["title"][0],author=item["author"][0]["family"],
                           date=item["published"]["date-parts"][0][0])
            print(out, flush=True)
            return key, out
        except Exception as e:
            problem = str(e)
    print("UNVERIFIED",key,problem,flush=True)
    return key, None

if __name__ == "__main__":
    path = Path("source_records.json")
    data = {k:v for k,v in json.loads(path.read_text()).items()
            if k in titles or (k in IDs and v["title"].startswith("Title:")) or k=="10.2312/hpg.20161189"} if path.exists() else {}
    with ThreadPoolExecutor(5) as pool:
        for k,v in pool.map(fetch, [key for key in IDs+titles+["10.2312/hpg.20161189"] if key not in data]):
            if v is not None:
                data[k] = v
    path.write_text(json.dumps(data, indent=2))
