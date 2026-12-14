import json

import pytest
from pydantic import BaseModel
from stensor_agent_kit import LLMClient, LLMError, Storage
from stensor_agent_kit.llm import extract_json


class Answer(BaseModel):
    n: int


def scripted(*replies):
    queue = list(replies)
    calls = []

    async def chat(messages, temperature, max_tokens):
        calls.append(len(messages))
        return queue.pop(0), None

    return chat, calls


def test_extract_json_handles_fences_and_nesting():
    assert json.loads(extract_json('noise ```json\n{"a": {"b": "}"}}\n``` tail')) == {
        "a": {"b": "}"}
    }
    with pytest.raises(LLMError):
        extract_json('{"a": 1')
    with pytest.raises(LLMError):
        extract_json("no json here")


async def test_complete_json_ok_first_try(tmp_path):
    chat, calls = scripted('{"n": 3}')
    client = LLMClient(chat=chat, log_dir=tmp_path)
    result = await client.complete_json(label="t", system="s", user="u", schema=Answer)
    assert result.n == 3 and calls == [2]
    assert len(list(tmp_path.glob("t-*.json"))) == 1


async def test_complete_json_repairs_once():
    chat, calls = scripted('{"n": "abc"}', '{"n": 5}')
    result = await LLMClient(chat=chat).complete_json(
        label="t", system="s", user="u", schema=Answer
    )
    assert result.n == 5 and calls == [2, 4]  # repair round appends assistant + user turns


async def test_complete_json_gives_up_after_repair():
    chat, _ = scripted("nope", "still nope")
    with pytest.raises(LLMError, match="JSON hợp lệ"):
        await LLMClient(chat=chat).complete_json(label="t", system="s", user="u", schema=Answer)


async def test_missing_api_key_is_explicit():
    from stensor_agent_kit import LLMSettings

    client = LLMClient(LLMSettings(openai_api_key=""))
    with pytest.raises(LLMError, match="OPENAI_API_KEY"):
        await client.complete_json(label="t", system="s", user="u", schema=Answer)


def test_storage_blocks_path_traversal(tmp_path):
    storage = Storage(tmp_path)
    assert storage.dir("projects", "p1").is_dir()
    with pytest.raises(ValueError):
        storage.path("..", "etc")
    file = storage.path("a", "b.txt", create_parent=True)
    assert storage.relative(file) == "a/b.txt"
