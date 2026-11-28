"""Acceptance LIC-3793: on the home, a chat connection that fails right away keeps the visitor's question first.

The question is appended inside the view-transition callback, which runs a frame after `ask()` returns. When the
connection is refused at once, `fail()` used to run before that callback: the error notice landed above the question and
the typing dots (added by the same callback) were never cleaned up.

criterion -> test (max 2 per criterion)
c1 | on an early failure the question is rendered first and the error comes after it | EarlyFailure::test_c1_ask_waits_for_the_question_before_failing
c2 | the typing indicator is removed on that failure | EarlyFailure::test_c2_fail_removes_the_typing_dots_and_enter_chat_reports_when_it_rendered

Stdlib only; the checks read the order in `site/assets/home.js` (the repo has no browser harness).
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME_JS = (ROOT / "site" / "assets" / "home.js").read_text(encoding="utf-8")


def _function(name: str, *, is_async: bool = False) -> str:
    prefix = "async function" if is_async else "function"
    match = re.search(rf"^{prefix} {name}\(.*?\n\}}\n", HOME_JS, re.S | re.M)
    assert match, f"{name}() is missing"
    return match.group(0)


class EarlyFailure(unittest.TestCase):
    def test_c1_ask_waits_for_the_question_before_failing(self):
        ask = _function("ask", is_async=True)
        # the question (addUser + startTurn) is the callback handed to enterChat, and enterChat says when it ran
        self.assertRegex(ask, r"shown = enterChat\(go\)")
        catch = ask[ask.index("catch (error)"):]
        self.assertIn("await shown", catch)
        self.assertLess(catch.index("await shown"), catch.index("fail(error)"))
        # opened from the bubble the question is added on the spot: nothing to wait for
        self.assertRegex(ask, r"if \(fromPanel\) go\(\)")

    def test_c2_fail_removes_the_typing_dots_and_enter_chat_reports_when_it_rendered(self):
        fail = _function("fail")
        self.assertIn("querySelectorAll('.typing')", fail)
        self.assertIn("row.remove()", fail)
        enter = _function("enterChat")
        self.assertIn("return done", enter)
        # the promise settles after the callback, even if the callback throws
        self.assertRegex(enter, r"try \{[^}]*callback\(\)[^}]*\} finally \{\s*rendered\(\)")


if __name__ == "__main__":
    unittest.main()
