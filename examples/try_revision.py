"""Try a safe revision and a conflicting hand edit in a temporary folder."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills/human-ai-workspace/scripts")
)
import revise


def try_edit(folder, conflict):
    poster = folder / "海报.md"
    original = (Path(__file__).parent / "riverwalk/图文/历史/海报.md").read_bytes()
    poster.write_bytes(original)
    plan = revise.prepare(poster, folder / "work")
    job = Path(plan["job"])
    candidate = Path(plan["candidate"])
    candidate.write_bytes(
        original.replace("河畔夜游".encode(), "沿河看星星".encode(), 1)
    )
    sha = revise.check(poster, job)["sha256"]
    expected = (Path(__file__).parent / "riverwalk/图文/海报.md").read_bytes()
    if (
        candidate.read_bytes() != expected
        or Path(plan["backup"]).read_bytes() != original
    ):
        raise RuntimeError("Check the candidate and the original poster.")

    if conflict:
        edited = original + "下雨改期。\n".encode()
        poster.write_bytes(edited)
        try:
            revise.check(poster, job, sha, apply=True)
        except revise.Blocked as exc:
            if (
                "source changed" not in str(exc)
                or poster.read_bytes() != edited
                or candidate.read_bytes() != expected
            ):
                raise
            print(
                "检测到临时手改，已停止替换。原稿多出的「下雨改期。」和候选稿都还在。"
            )
            return
        raise RuntimeError("A hand edit was overwritten.")

    revise.check(poster, job, sha, apply=True)
    revise.check(poster, job, sha, verify=True)
    if poster.read_bytes() != expected or list(folder.glob("*.md")) != [poster]:
        raise RuntimeError("Unexpected published poster.")
    print("海报.md 原名更新，旧稿可恢复。手改的最后一句保留。")
    print(poster.read_text(encoding="utf-8"))


if __name__ == "__main__":
    for conflict in (False, True):
        with TemporaryDirectory() as tmp:
            try_edit(Path(tmp).resolve(), conflict)
