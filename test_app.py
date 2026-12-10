"""백엔드 경로를 Flask 시험 클라이언트로 한 번씩 돌린다. 바깥 호출 시험은 네트워크가 있어야 통과한다."""

import importlib.util
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def load_app(data_dir):
    os.environ["DATA_DIR"] = data_dir
    spec = importlib.util.spec_from_file_location("miniapp", os.path.join(HERE, "mini-app", "app.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.app


def main():
    with tempfile.TemporaryDirectory() as tmp:
        client = load_app(tmp).test_client()

        d = client.get("/api/load").get_json()
        assert d["items"] == [] and d["first_open"], d
        first_open = d["first_open"]

        assert client.post("/api/items", json={"name": ""}).status_code == 400
        d = client.post("/api/items", json={"name": "우유"}).get_json()
        assert [i["name"] for i in d["items"]] == ["우유"], d
        client.post("/api/items", json={"name": "달걀"})
        milk = d["items"][0]["id"]

        d = client.post("/api/items/toggle", json={"id": milk}).get_json()
        assert [(i["name"], i["done"]) for i in d["items"]] == [("달걀", 0), ("우유", 1)], d

        d = client.post("/api/items/clear-done", json={}).get_json()
        assert [i["name"] for i in d["items"]] == ["달걀"], d

        # 다시 열기: 새 앱 인스턴스가 같은 폴더의 DB를 읽는다
        client2 = load_app(tmp).test_client()
        d = client2.get("/api/load").get_json()
        assert [i["name"] for i in d["items"]] == ["달걀"] and d["first_open"] == first_open, d

        env = client2.get("/api/env").get_json()
        assert env["db_path"].startswith(tmp), env

        out = client2.post("/api/check-outside", json={}).get_json()
        print("바깥 호출:", out["ok"], out["ms"], "ms", out["detail"][:60])
        assert out["ok"], out
    print("모두 통과")


if __name__ == "__main__":
    sys.exit(main())
