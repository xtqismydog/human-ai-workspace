"""Create a new, disposable catalogue from the fictional library example."""
import argparse
import json
from pathlib import Path
import shutil
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "skills/human-ai-workspace/scripts"))
import workspace_helper as helper


def populate(destination):
    destination.mkdir(exist_ok=False)
    plans = [
        ("first-cut", "把夜间还书的三步写成短片",
         "读者下班后赶到图书馆，得知道往哪走、找什么、怎样确认投递。",
         "先对照口播读三条字幕，录完音再核对每句出现的时间。",
         "字幕尚未对照实录。", "核对封面有没有说清楚还书地点。",
         "2026-05-06T02:00:00Z", "2026-05-06T02:35:00Z",
         [("cover", "封面文案", "cover.md"), ("script", "口播稿", "script.md"),
          ("captions", "字幕", "captions.srt")]),
        ("east-gate", "让读者在封面上就看到东门",
         "上次封面只说了还书时间，读者到了图书馆还得绕一圈找入口。",
         "现在第一行写了东门，第二行保留闭馆后也能还书的信息。口播和字幕沿用上次的内容。",
         "文字已核对，手机缩略图未检查，视频尚未导出。",
         "把封面缩到手机列表大小，请第一次看到它的人说出还书地点。",
         "2026-05-08T09:10:00Z", "2026-05-08T09:45:00Z",
         [("cover", "封面文案", "cover.md")]),
    ]
    for sid, summary, why, how, limit, action, start, end, files in plans:
        source = REPO / "examples/library/work" / sid
        folder = destination / "work" / sid
        folder.mkdir(parents=True)
        shutil.copyfile(source / "check.md", folder / "check.md")
        plan = dict(task_id="library", language="zh", summary=summary, next_action=action,
                    session=dict(id=sid, why=why, how=how, started_at=start, ended_at=end),
                    verification=dict(status="partial", limit=limit, evidence=[f"work/{sid}/check.md"]),
                    artifacts=[])
        for key, label, name in files:
            shutil.copyfile(source / name, folder / name)
            plan["artifacts"].append(dict(artifact_id=key, label=label, source=f"work/{sid}/{name}"))
        (folder / "plan.json").write_bytes(helper._json_bytes(plan))
        helper.publish(destination, plan, apply=True)
    checked = helper.audit(destination, hash_files=True)
    if checked["status"] != "ok":
        raise RuntimeError(json.dumps(checked))
    return destination / helper.ENTRY


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_folder", type=Path)
    args = parser.parse_args()
    try:
        print(populate(args.new_folder.absolute()).resolve())
    except FileExistsError:
        parser.error("Choose a new directory. Existing directories are left alone.")
