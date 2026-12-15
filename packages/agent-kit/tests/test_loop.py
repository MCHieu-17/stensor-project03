import json

from pydantic import BaseModel
from stensor_agent_kit import LLMClient, Tool, ToolLoop, ToolResult, describe_tools
from stensor_agent_kit.runner import TaskCancelled


class NoArgs(BaseModel):
    pass


class SetArgs(BaseModel):
    ch: int
    text: str
    tags: list[str] | None = None


def scripted(*actions):
    queue = [a if isinstance(a, str) else json.dumps(a) for a in actions]
    seen: list[list[dict]] = []

    async def chat(messages, temperature, max_tokens):
        seen.append(messages)
        return queue.pop(0), None

    return LLMClient(chat=chat), seen


def make_loop(llm, tools, **kw):
    return ToolLoop(llm, label="t", system="SYS", tools=tools, brief="BRIEF", state=lambda: "STATE", **kw)


def tools_with(store):
    async def set_scene(a):
        if len(a.text) > 5:
            return ToolResult(False, "text quá dài (tối đa 5)")
        store[a.ch] = a.text
        return ToolResult(True, "đã đặt", note=f"ch{a.ch}")

    async def finish(_):
        return ToolResult(True, "xong", done=True)

    return [
        Tool("set_scene", "đặt cảnh", SetArgs, set_scene),
        Tool("finish", "kết thúc", NoArgs, finish),
    ]


async def test_runs_tools_until_finish_and_feeds_back_the_result():
    store: dict = {}
    llm, seen = scripted(
        {"tool": "set_scene", "args": {"ch": 1, "text": "dài quá mức"}},  # rejected
        {"tool": "set_scene", "args": {"ch": 1, "text": "ok"}},
        {"tool": "finish", "args": {}},
    )
    out = await make_loop(llm, tools_with(store)).run()
    assert out.finished and out.steps == 3 and store == {1: "ok"}
    # step 2 carries the error of step 1; every step carries the static brief and the state
    second = seen[1][-1]["content"]
    assert "LỖI" in second and "tối đa 5" in second and "BRIEF" in second and "STATE" in second
    assert "set_scene → lỗi" in seen[2][-1]["content"]


async def test_the_prompt_stays_flat_instead_of_growing_with_history():
    store: dict = {}
    llm, seen = scripted(*[{"tool": "set_scene", "args": {"ch": i, "text": "ok"}} for i in range(8)], {"tool": "finish", "args": {}})
    await make_loop(llm, tools_with(store), max_steps=12).run()
    assert all(len(m) == 2 for m in seen)  # always system + one user message
    assert len(seen[-1][-1]["content"]) < len(seen[0][-1]["content"]) + 900  # log is capped to the last lines


async def test_bad_arguments_and_unknown_tools_become_results_not_crashes():
    llm, seen = scripted(
        {"tool": "set_scene", "args": {"ch": "x"}},
        {"tool": "nope", "args": {}},
        {"tool": "finish", "args": {}},
    )
    out = await make_loop(llm, tools_with({})).run()
    assert out.finished
    assert "Tham số sai" in seen[1][-1]["content"]
    assert "Không có công cụ 'nope'" in seen[2][-1]["content"]


async def test_per_tool_call_cap():
    calls = []

    async def preview(_):
        calls.append(1)
        return ToolResult(True, "ảnh")

    tools = [Tool("preview", "xem", NoArgs, preview, max_calls=2), *tools_with({})[1:]]
    llm, seen = scripted(*[{"tool": "preview", "args": {}}] * 3, {"tool": "finish", "args": {}})
    out = await make_loop(llm, tools).run()
    assert out.finished and len(calls) == 2
    assert "Đã hết lượt dùng preview" in seen[3][-1]["content"]


async def test_gives_up_after_the_step_cap_or_after_garbage():
    llm, _ = scripted(*[{"tool": "set_scene", "args": {"ch": 1, "text": "ok"}}] * 3)
    out = await make_loop(llm, tools_with({}), max_steps=3).run()
    assert not out.finished and "hết 3 bước" in out.reason

    # JSON-mode garbage: complete_json retries once itself (2 chat calls per step), 3 bad steps in a row stop the loop
    llm, _ = scripted(*["không phải json"] * 6)
    out = await make_loop(llm, tools_with({})).run()
    assert not out.finished and "không hợp lệ" in out.reason and out.steps == 3


async def test_a_crashing_tool_is_reported_and_cancellation_passes_through():
    async def boom(_):
        raise RuntimeError("hỏng rồi")

    llm, seen = scripted({"tool": "boom", "args": {}}, {"tool": "finish", "args": {}})
    out = await make_loop(llm, [Tool("boom", "lỗi", NoArgs, boom), *tools_with({})[1:]]).run()
    assert out.finished and "Lỗi công cụ: hỏng rồi" in seen[1][-1]["content"]

    def cancelled():
        raise TaskCancelled()

    llm, _ = scripted({"tool": "finish", "args": {}})
    try:
        await make_loop(llm, tools_with({}), check_cancelled=cancelled).run()
    except TaskCancelled:
        pass
    else:
        raise AssertionError("cancellation must not be swallowed")


def test_describe_tools_is_one_compact_line_per_tool():
    text = describe_tools(tools_with({}))
    assert "- set_scene(ch: int, text: string, tags?: [string]) — đặt cảnh" in text
    assert "- finish() — kết thúc" in text


def reading_tools(store):
    reads: list[str] = []

    async def doc(a):
        reads.append(a.text)
        return ToolResult(True, f"tài liệu {a.text}")

    return [Tool("doc", "đọc tài liệu", SetArgs, doc, read_only=True), *tools_with(store)], reads


async def test_repeating_the_same_lookup_is_refused_and_a_write_is_demanded():
    store: dict = {}
    tools, reads = reading_tools(store)
    llm, seen = scripted(
        {"tool": "doc", "args": {"ch": 1, "text": "a"}},
        {"tool": "doc", "args": {"ch": 1, "text": "a"}},  # identical: not executed again
        {"tool": "set_scene", "args": {"ch": 1, "text": "ok"}},
        {"tool": "finish", "args": {}},
    )
    out = await make_loop(llm, tools).run()
    assert out.finished and reads == ["a"] and store == {1: "ok"}
    assert "y hệt ở bước 1" in seen[2][-1]["content"]


async def test_too_many_lookups_in_a_row_are_cut_off():
    store: dict = {}
    tools, reads = reading_tools(store)
    llm, seen = scripted(
        *({"tool": "doc", "args": {"ch": 1, "text": t}} for t in "abcd"),  # the 4th is one too many
        {"tool": "set_scene", "args": {"ch": 1, "text": "ok"}},
        {"tool": "finish", "args": {}},
    )
    out = await make_loop(llm, tools).run()
    assert out.finished and reads == ["a", "b", "c"]
    assert "lượt tra cứu liên tiếp" in seen[4][-1]["content"]


async def test_a_model_that_only_looks_things_up_is_stopped():
    store: dict = {}
    tools, _ = reading_tools(store)
    llm, _ = scripted(*({"tool": "doc", "args": {"ch": 1, "text": t}} for t in "abcdefgh"))
    out = await make_loop(llm, tools, max_steps=12).run()
    assert not out.finished and "tra cứu" in out.reason and out.steps < 12


async def test_an_image_result_is_shown_to_the_model_on_the_next_step():
    async def look(_):
        return ToolResult(True, "đây là ảnh", image=b"\xff\xd8jpeg")

    async def finish(_):
        return ToolResult(True, "xong", done=True)

    llm, seen = scripted({"tool": "look", "args": {}}, {"tool": "finish", "args": {}})
    out = await make_loop(llm, [Tool("look", "xem", NoArgs, look), Tool("finish", "kết thúc", NoArgs, finish)]).run()
    assert out.finished
    parts = seen[1][-1]["content"]
    assert isinstance(parts, list) and parts[0]["type"] == "text" and "đây là ảnh" in parts[0]["text"]
    assert parts[1]["type"] == "image_url" and parts[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert isinstance(seen[0][-1]["content"], str)  # no image before there is one


async def test_a_model_that_cannot_see_gets_text_only_from_then_on():
    calls: list[object] = []

    async def chat(messages, temperature, max_tokens):
        content = messages[-1]["content"]
        calls.append(content)
        if isinstance(content, list):
            raise RuntimeError("400 Bad Request: image input is not supported by this model")
        return json.dumps({"tool": "look" if len(calls) == 1 else "finish", "args": {}}), None

    async def look(_):
        return ToolResult(True, "ảnh", image=b"x")

    async def finish(_):
        return ToolResult(True, "xong", done=True)

    loop = make_loop(LLMClient(chat=chat), [Tool("look", "xem", NoArgs, look), Tool("finish", "kết thúc", NoArgs, finish)])
    out = await loop.run()
    assert out.finished and loop.vision is False
    assert [isinstance(c, list) for c in calls] == [False, True, False]  # the refused image step was asked again as text
