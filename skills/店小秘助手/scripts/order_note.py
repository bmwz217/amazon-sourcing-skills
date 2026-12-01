"""Append a customer-service note to one previously identified Dianxiaomi package."""

ORIGIN = "https://www.dianxiaomi.com"
DETAIL = "/api/package/detail.json"
ADD = "/api/dxmPackageComment/add.json"


def add_order_note(post_form, *, package_id, shop_id, order_id, content, history="", **detail_context):
    """post_form(url, fields) must use the authorized session, return decoded JSON,
    and never retry POST automatically. Resolve the shop/order/package before calling.
    """
    if not isinstance(package_id, str) or not package_id.isascii() or not package_id.isdigit():
        raise ValueError("package_id 必须是店小秘包裹 ID 字符串")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("备注内容不能为空")
    if detail_context.keys() - {"orderShippedId", "detailType"}:
        raise ValueError("订单详情附加参数无效")
    context = {"packageId": package_id}
    if history is not None:
        context["history"] = history
    detail = {**context, **{k: v for k, v in detail_context.items() if v is not None}}

    def call(path, fields):
        result = post_form(ORIGIN + path, fields)
        if str(result.get("code")) != "0":
            raise RuntimeError("店小秘请求失败，业务码 " + str(result.get("code")))
        return result["data"]

    def matching_notes():
        parent = call(DETAIL, detail).get("parentOrder")
        if not isinstance(parent, dict):
            raise ValueError("详情无订单，请核对 history 和包裹 ID")
        if str(parent.get("shopId")) != str(shop_id) or parent.get("orderId") != order_id:
            raise ValueError("订单详情与目标店铺或 Amazon 订单号不符")
        comments = parent["commentList"]
        if not isinstance(comments, list):
            raise ValueError("详情缺少可核对的备注列表")
        return [row for row in comments if row.get("commentType") == "sys_service"
                and row.get("content") == content]

    if matching_notes():
        return "already_present"
    fields = {**context, "commentType": "sys_service", "color": "009926", "content": content}
    try:
        added = call(ADD, fields)
    except Exception as error:
        if matching_notes():
            return "confirmed"
        raise RuntimeError("回查未找到备注，请核对订单后再决定是否重试") from error

    rows = matching_notes()
    note_id = added.get("id") if isinstance(added, dict) else None
    if note_id is not None:
        rows = [row for row in rows if str(row.get("idStr") or row.get("id")) == str(note_id)]
    if not rows:
        raise RuntimeError("已提交，详情尚未确认，请只读回查")
    return "confirmed"
