"""2026-12-28 v0.19 归档附带的旧通用通知组件。当前首回踩提醒使用 server.py 中的 rp_send。"""
import json
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")


def _request(url: str, payload: dict | None = None, timeout: int = 15):
    """返回 (是否成功, 响应/错误详情)。"""
    try:
        if payload is None:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
        else:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(url, data=body, method="POST",
                                         headers={"Content-Type": "application/json",
                                                  "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            text = r.read().decode("utf-8", "ignore")
            if text:
                try:
                    j = json.loads(text)
                    if "errcode" in j:
                        return j.get("errcode") == 0, text
                    if "code" in j and "msg" in j:
                        return j.get("code") == 0, text
                except ValueError:
                    pass
            return r.status == 200, text[:200]
    except Exception as exc:
        return False, str(exc)[:200]


def send(cfg: dict, title: str, body: str):
    """逐个通道发送，返回 (成功通道, 失败详情)。"""
    n = (cfg or {}).get("notify") or {}
    if not n.get("enabled"):
        return [], ["notify 未启用"]

    ok, errs = [], []

    bark = (n.get("bark") or "").strip().rstrip("/")
    if bark:
        url = f"{bark}/{urllib.parse.quote(title)}/{urllib.parse.quote(body)}?group=TradingDesk&isArchive=1"
        good, detail = _request(url)
        (ok if good else errs).append("bark" if good else f"bark: {detail}")

    wecom = (n.get("wecom") or "").strip()
    if wecom:
        good, detail = _request(wecom, {"msgtype": "text",
                                        "text": {"content": f"{title}\n{body}"}})
        (ok if good else errs).append("wecom" if good else f"wecom: {detail}")

    ding = (n.get("dingtalk") or "").strip()
    if ding:
        content = f"{title}\n{body}"
        kw = (n.get("dingtalk_keyword") or "").strip()
        if kw and kw not in content:
            content = f"{content}\n{kw}"
        good, detail = _request(ding, {"msgtype": "text", "text": {"content": content}})
        (ok if good else errs).append("dingtalk" if good else f"dingtalk: {detail}")

    hook = (n.get("webhook") or "").strip()
    if hook:
        good, detail = _request(hook, {"title": title, "body": body})
        (ok if good else errs).append("webhook" if good else f"webhook: {detail}")

    return ok, errs
