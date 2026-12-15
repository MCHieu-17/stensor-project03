import pytest
from marketing_producer.director.feedback import chapters_in


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("Chương 3 chữ quá nhiều", {3}),
        ("sửa chương 2 và chương 4 cho đỡ tĩnh", {2, 4}),
        ("chương 2, 3 và 5 đổi layout", {2, 3, 5}),
        ("chương 2-4 thêm chuyển động", {2, 3, 4}),
        ("chương 2 đến 4 thêm chuyển động", {2, 3, 4}),
        ("chương cuối thiếu CTA", {6}),
        ("chương đầu mở bằng số to", {1}),
        ("chương 9 không có", None),  # no such chapter: treat as unscoped rather than lock everything
        ("thêm hiệu ứng cho cả video", None),
        ("chương 3 và toàn bộ video cần nhạc nhẹ hơn", None),
        ("đổi màu chữ", None),
        ("", None),
    ],
)
def test_chapters_named_in_the_feedback(text, want):
    assert chapters_in(text, 6) == want
