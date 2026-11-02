"""Tải 5 video bọt khí mẫu (Mixkit, Pixabay, Pexels) về examples/real/. Chạy:  python tai_video_mau.py [thư_mục_đích]
Video của bên thứ ba không nằm trong repo (giấy phép không cho phân phối lại nguyên bản); xem examples/real/NGUON_VIDEO.txt."""
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
VIDEOS = [
    ("mixkit_bubbles_isolated_180.mp4", "https://assets.mixkit.co/videos/180/180-720.mp4", "https://mixkit.co/"),
    ("mixkit_bubble_plume_177.mp4", "https://assets.mixkit.co/videos/177/177-720.mp4", "https://mixkit.co/"),
    ("mixkit_fine_bubbles_178.mp4", "https://assets.mixkit.co/videos/178/178-720.mp4", "https://mixkit.co/"),
    ("pixabay_sparse_bubbles_31611.mp4", "https://cdn.pixabay.com/video/2020/01/26/31611-387688517_large.mp4", "https://pixabay.com/"),
    ("pexels_dense_bubbles_7565442.mp4", "https://videos.pexels.com/video-files/7565442/7565442-hd_1080_1920_25fps.mp4", "https://www.pexels.com/"),
]


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "examples", "real")
    os.makedirs(out, exist_ok=True)
    for name, url, ref in VIDEOS:
        path = os.path.join(out, name)
        if os.path.exists(path):
            print("đã có", name)
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref})
            with urllib.request.urlopen(req, timeout=120) as r, open(path + ".part", "wb") as fh:
                while chunk := r.read(1 << 20):
                    fh.write(chunk)
            os.replace(path + ".part", path)
            print("đã tải", name, f"{os.path.getsize(path) / 1e6:.1f} MB")
        except Exception as e:  # noqa: BLE001 - report and continue with the next clip
            print("LỖI", name, e)
            if os.path.exists(path + ".part"):
                os.remove(path + ".part")


if __name__ == "__main__":
    main()
