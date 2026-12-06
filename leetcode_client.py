"""
leetcode_client.py - Pulls problems from LeetCode's public GraphQL API.

Used for the "Daily problem" and "Random problem" buttons on the coding
page. These problems come without test cases, so the page runs your code
as a scratchpad and links to LeetCode for official submission.

Everything is cached in memory, and any network failure returns None so
the page can fall back to the built-in problem set.
"""

import random
import time
from html.parser import HTMLParser
from html import escape

import requests

GRAPHQL_URL = "https://leetcode.com/graphql"
HEADERS = {
    "Content-Type": "application/json",
    "Referer": "https://leetcode.com/problemset/",
    "User-Agent": "Mozilla/5.0 (compatible; lockinterview/1.0)",
}
TIMEOUT_S = 8
_cache = {}


def _cached(key, ttl, fn):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    value = fn()
    if value is not None:
        _cache[key] = (time.time(), value)
    return value


def _gql(query, variables=None):
    resp = requests.post(GRAPHQL_URL, json={"query": query, "variables": variables or {}},
                         headers=HEADERS, timeout=TIMEOUT_S)
    resp.raise_for_status()
    data = resp.json()
    if data.get("errors"):
        raise RuntimeError(data["errors"][0].get("message", "GraphQL error"))
    return data["data"]


QUESTION_FIELDS = """
  questionFrontendId title titleSlug difficulty isPaidOnly content
  topicTags { name }
  codeSnippets { langSlug code }
"""


class _Sanitizer(HTMLParser):
    """Keep LeetCode's formatting tags; drop scripts, styles, handlers and unknown tags."""

    ALLOWED = {"p", "strong", "b", "em", "i", "code", "pre", "ul", "ol", "li", "sup", "sub", "br", "span", "div", "img", "u", "font"}
    DROP_CONTENT = {"script", "style", "iframe", "object"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.DROP_CONTENT:
            self.skip += 1
            return
        if self.skip or tag not in self.ALLOWED:
            return
        if tag == "font":
            tag = "span"
        if tag == "img":
            src = dict(attrs).get("src", "")
            if src.startswith("https://"):
                self.out.append(f'<img src="{escape(src)}" alt="" loading="lazy">')
            return
        self.out.append(f"<{tag}>")

    def handle_endtag(self, tag):
        if tag in self.DROP_CONTENT:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip or tag not in self.ALLOWED or tag in ("img", "br"):
            return
        self.out.append(f"</{'span' if tag == 'font' else tag}>")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(escape(data))


def sanitize_html(html):
    parser = _Sanitizer()
    parser.feed(html or "")
    parser.close()
    return "".join(parser.out)


def _to_problem(q, date=None):
    if not q or q.get("isPaidOnly") or not q.get("content"):
        return None
    snippets = {s["langSlug"]: s["code"] for s in (q.get("codeSnippets") or [])}
    return {
        "id": "lc-" + q["titleSlug"],
        "source": "leetcode",
        "title": f"{q['questionFrontendId']}. {q['title']}",
        "difficulty": q["difficulty"],
        "topics": [t["name"] for t in (q.get("topicTags") or [])][:4],
        "description": sanitize_html(q["content"]),
        "url": f"https://leetcode.com/problems/{q['titleSlug']}/",
        "date": date,
        "starter": {
            "javascript": snippets.get("javascript", "// Write your solution here\n"),
            "python": snippets.get("python3", snippets.get("python", "# Write your solution here\n")),
        },
        "tests": [],
    }


def daily_problem():
    def fetch():
        try:
            data = _gql("query { activeDailyCodingChallengeQuestion { date question {" + QUESTION_FIELDS + "} } }")
            d = data["activeDailyCodingChallengeQuestion"]
            return _to_problem(d["question"], d.get("date"))
        except Exception as exc:
            print(f"[leetcode] daily problem unavailable: {exc}")
            return None
    return _cached("daily", 3600, fetch)


def random_problem(difficulty=None):
    difficulty = (difficulty or "").upper()
    filters = {"difficulty": difficulty} if difficulty in ("EASY", "MEDIUM", "HARD") else {}
    list_query = """
      query list($skip: Int, $limit: Int, $filters: QuestionListFilterInput) {
        problemsetQuestionList: questionList(categorySlug: "", limit: $limit, skip: $skip, filters: $filters) {
          total: totalNum
          questions: data { titleSlug isPaidOnly }
        }
      }"""
    try:
        total = _cached(f"total:{difficulty}", 86400,
                        lambda: _gql(list_query, {"skip": 0, "limit": 1, "filters": filters})["problemsetQuestionList"]["total"])
        if not total:
            return None
        for _ in range(3):  # a few tries in case we land on paid-only problems
            page = _gql(list_query, {"skip": random.randrange(max(1, total - 20)), "limit": 20, "filters": filters})
            free = [q["titleSlug"] for q in page["problemsetQuestionList"]["questions"] if not q["isPaidOnly"]]
            if free:
                return problem_by_slug(random.choice(free))
    except Exception as exc:
        print(f"[leetcode] random problem unavailable: {exc}")
    return None


def problem_by_slug(slug):
    def fetch():
        try:
            data = _gql("query q($titleSlug: String!) { question(titleSlug: $titleSlug) {" + QUESTION_FIELDS + "} }",
                        {"titleSlug": slug})
            return _to_problem(data["question"])
        except Exception as exc:
            print(f"[leetcode] problem {slug} unavailable: {exc}")
            return None
    return _cached(f"slug:{slug}", 86400, fetch)
