"""
coding_bank.py - Coding interview problems with runnable test cases.

Each problem defines a function signature for JavaScript and Python and a
list of tests. Code runs in the candidate's browser (a Web Worker for
JavaScript, Pyodide for Python), so nothing user-written ever executes on
the server.

compare modes:
  exact             deep equality
  unordered         order of the top-level list does not matter
  unordered_nested  order of groups and of items inside each group does not matter
"""


def _p(pid, title, difficulty, topics, description, examples, constraints,
       js_name, py_name, params, returns, tests, hints, approach,
       compare="exact", visible=2):
    return {
        "id": pid,
        "title": title,
        "difficulty": difficulty,
        "topics": topics,
        "description": description,
        "examples": examples,
        "constraints": constraints,
        "function": {"javascript": js_name, "python": py_name},
        "params": [{"name": n, "js": j, "py": p} for n, j, p in params],
        "returns": {"js": returns[0], "py": returns[1]},
        "tests": [{"args": a, "expected": e} for a, e in tests],
        "visible": visible,
        "compare": compare,
        "hints": hints,
        "approach": approach,
    }


PROBLEMS = [
    _p("two-sum", "Two Sum", "Easy", ["Arrays", "Hash map"],
       "<p>Given an array of integers <code>nums</code> and an integer <code>target</code>, return the indices of the two numbers that add up to <code>target</code>.</p>"
       "<p>Exactly one solution exists, and you may not use the same element twice. Return the indices in increasing order.</p>",
       [{"input": "nums = [2, 7, 11, 15], target = 9", "output": "[0, 1]", "explanation": "nums[0] + nums[1] = 9"},
        {"input": "nums = [3, 2, 4], target = 6", "output": "[1, 2]"}],
       ["2 ≤ nums.length ≤ 10⁴", "-10⁹ ≤ nums[i], target ≤ 10⁹"],
       "twoSum", "two_sum",
       [("nums", "number[]", "List[int]"), ("target", "number", "int")], ("number[]", "List[int]"),
       [([[2, 7, 11, 15], 9], [0, 1]), ([[3, 2, 4], 6], [1, 2]), ([[3, 3], 6], [0, 1]),
        ([[-1, -2, -3, -4, -5], -8], [2, 4]), ([[0, 4, 3, 0], 0], [0, 3]), ([[1, 5, 9, 14, 20], 34], [3, 4])],
       ["A brute-force double loop is O(n²). Can you remember what you have already seen?",
        "For each number x, you need target − x. Store seen values in a hash map from value to index."],
       {"summary": "One pass with a hash map from value to index. For each x, check whether target − x was already seen.", "time": "O(n)", "space": "O(n)"}),

    _p("valid-parentheses", "Valid Parentheses", "Easy", ["Stack", "Strings"],
       "<p>Given a string <code>s</code> containing only the characters <code>()[]{}</code>, decide whether it is valid.</p>"
       "<p>A string is valid when every opening bracket is closed by the same type of bracket, in the correct order.</p>",
       [{"input": "s = \"()[]{}\"", "output": "true"}, {"input": "s = \"(]\"", "output": "false"}],
       ["1 ≤ s.length ≤ 10⁴"],
       "isValid", "is_valid",
       [("s", "string", "str")], ("boolean", "bool"),
       [(["()[]{}"], True), (["(]"], False), (["([{}])"], True), (["(("], False),
        (["]"], False), (["{[]}()"], True), (["([)]"], False)],
       ["The most recent unmatched opening bracket must be closed first. Which structure gives you \"most recent\"?",
        "Push opening brackets on a stack. On a closing bracket, the top of the stack must be its partner."],
       {"summary": "Stack of opening brackets; pop and compare on each closing bracket; valid if the stack ends empty.", "time": "O(n)", "space": "O(n)"}),

    _p("best-time-stock", "Best Time to Buy and Sell Stock", "Easy", ["Arrays", "Greedy"],
       "<p>You are given <code>prices</code>, where <code>prices[i]</code> is a stock's price on day <code>i</code>. Choose one day to buy and a later day to sell.</p>"
       "<p>Return the maximum profit you can make, or <code>0</code> if no profit is possible.</p>",
       [{"input": "prices = [7, 1, 5, 3, 6, 4]", "output": "5", "explanation": "Buy at 1, sell at 6."},
        {"input": "prices = [7, 6, 4, 3, 1]", "output": "0"}],
       ["1 ≤ prices.length ≤ 10⁵"],
       "maxProfit", "max_profit",
       [("prices", "number[]", "List[int]")], ("number", "int"),
       [([[7, 1, 5, 3, 6, 4]], 5), ([[7, 6, 4, 3, 1]], 0), ([[1]], 0), ([[2, 4, 1]], 2), ([[3, 2, 6, 5, 0, 3]], 4)],
       ["For each day as a selling day, what is the best day to have bought?",
        "Track the minimum price seen so far as you scan left to right."],
       {"summary": "Scan once, keeping the lowest price so far and the best profit of selling today.", "time": "O(n)", "space": "O(1)"}),

    _p("group-anagrams", "Group Anagrams", "Medium", ["Hash map", "Strings", "Sorting"],
       "<p>Given an array of strings <code>strs</code>, group the anagrams together. You may return the groups in any order, and the words inside each group in any order.</p>",
       [{"input": "strs = [\"eat\",\"tea\",\"tan\",\"ate\",\"nat\",\"bat\"]", "output": "[[\"bat\"],[\"nat\",\"tan\"],[\"ate\",\"eat\",\"tea\"]]"}],
       ["1 ≤ strs.length ≤ 10⁴", "strs[i] consists of lowercase English letters"],
       "groupAnagrams", "group_anagrams",
       [("strs", "string[]", "List[str]")], ("string[][]", "List[List[str]]"),
       [([["eat", "tea", "tan", "ate", "nat", "bat"]], [["bat"], ["nat", "tan"], ["ate", "eat", "tea"]]),
        ([[""]], [[""]]), ([["a"]], [["a"]]),
        ([["abc", "bca", "cab", "xyz", "zyx", "q"]], [["abc", "bca", "cab"], ["xyz", "zyx"], ["q"]])],
       ["Two words are anagrams when they have the same letters. What key could you compute for each word?",
        "Use the sorted word (or a 26-letter count) as a hash map key."],
       {"summary": "Map each word to a canonical key (sorted letters or letter counts) and bucket words by key.", "time": "O(n · k log k)", "space": "O(n · k)"},
       compare="unordered_nested", visible=1),

    _p("longest-substring", "Longest Substring Without Repeating Characters", "Medium", ["Sliding window", "Hash map"],
       "<p>Given a string <code>s</code>, return the length of the longest substring that contains no repeated characters.</p>",
       [{"input": "s = \"abcabcbb\"", "output": "3", "explanation": "\"abc\""},
        {"input": "s = \"pwwkew\"", "output": "3", "explanation": "\"wke\""}],
       ["0 ≤ s.length ≤ 5 · 10⁴"],
       "lengthOfLongestSubstring", "length_of_longest_substring",
       [("s", "string", "str")], ("number", "int"),
       [(["abcabcbb"], 3), (["pwwkew"], 3), (["bbbbb"], 1), ([""], 0), (["dvdf"], 3), (["abba"], 2), (["tmmzuxt"], 5)],
       ["Keep a window that never contains a duplicate. What do you do when the next character is already inside it?",
        "Store the last index of each character and jump the left edge past the previous occurrence."],
       {"summary": "Sliding window with a map of last-seen indices; move the left edge past any repeat.", "time": "O(n)", "space": "O(min(n, alphabet))"}),

    _p("product-except-self", "Product of Array Except Self", "Medium", ["Arrays", "Prefix sums"],
       "<p>Given an integer array <code>nums</code>, return an array <code>answer</code> where <code>answer[i]</code> is the product of every element except <code>nums[i]</code>.</p>"
       "<p>Solve it in O(n) time without using division.</p>",
       [{"input": "nums = [1, 2, 3, 4]", "output": "[24, 12, 8, 6]"},
        {"input": "nums = [-1, 1, 0, -3, 3]", "output": "[0, 0, 9, 0, 0]"}],
       ["2 ≤ nums.length ≤ 10⁵"],
       "productExceptSelf", "product_except_self",
       [("nums", "number[]", "List[int]")], ("number[]", "List[int]"),
       [([[1, 2, 3, 4]], [24, 12, 8, 6]), ([[-1, 1, 0, -3, 3]], [0, 0, 9, 0, 0]), ([[2, 3]], [3, 2]), ([[0, 0]], [0, 0]), ([[5, 1, 2]], [2, 10, 5])],
       ["answer[i] = (product of everything to the left) × (product of everything to the right).",
        "Fill the output with prefix products in one pass, then multiply in suffix products on a backward pass."],
       {"summary": "Prefix products left to right, then a running suffix product right to left.", "time": "O(n)", "space": "O(1) extra"}),

    _p("merge-intervals", "Merge Intervals", "Medium", ["Sorting", "Intervals"],
       "<p>Given an array of <code>intervals</code> where <code>intervals[i] = [start, end]</code>, merge all overlapping intervals and return the result sorted by start.</p>",
       [{"input": "intervals = [[1,3],[2,6],[8,10],[15,18]]", "output": "[[1,6],[8,10],[15,18]]"},
        {"input": "intervals = [[1,4],[4,5]]", "output": "[[1,5]]", "explanation": "Touching intervals overlap."}],
       ["1 ≤ intervals.length ≤ 10⁴"],
       "merge", "merge",
       [("intervals", "number[][]", "List[List[int]]")], ("number[][]", "List[List[int]]"),
       [([[[1, 3], [2, 6], [8, 10], [15, 18]]], [[1, 6], [8, 10], [15, 18]]), ([[[1, 4], [4, 5]]], [[1, 5]]),
        ([[[1, 4], [0, 4]]], [[0, 4]]), ([[[1, 4], [2, 3]]], [[1, 4]]), ([[[5, 6], [1, 2], [3, 4]]], [[1, 2], [3, 4], [5, 6]])],
       ["Overlaps are easy to spot once intervals are in order. Order by what?",
        "Sort by start, then extend the last merged interval while the next one starts before it ends."],
       {"summary": "Sort by start; extend the last merged interval or start a new one.", "time": "O(n log n)", "space": "O(n)"}),

    _p("search-rotated", "Search in Rotated Sorted Array", "Medium", ["Binary search"],
       "<p>A sorted array of distinct integers was rotated at an unknown pivot, for example <code>[0,1,2,4,5,6,7]</code> became <code>[4,5,6,7,0,1,2]</code>.</p>"
       "<p>Return the index of <code>target</code>, or <code>-1</code> if it is not present. Aim for O(log n).</p>",
       [{"input": "nums = [4,5,6,7,0,1,2], target = 0", "output": "4"},
        {"input": "nums = [4,5,6,7,0,1,2], target = 3", "output": "-1"}],
       ["1 ≤ nums.length ≤ 5000", "All values are distinct"],
       "search", "search",
       [("nums", "number[]", "List[int]"), ("target", "number", "int")], ("number", "int"),
       [([[4, 5, 6, 7, 0, 1, 2], 0], 4), ([[4, 5, 6, 7, 0, 1, 2], 3], -1), ([[1], 0], -1), ([[1], 1], 0),
        ([[5, 1, 3], 5], 0), ([[3, 1], 1], 1), ([[6, 7, 1, 2, 3, 4, 5], 6], 0)],
       ["At any midpoint, at least one half of the array is sorted.",
        "Check whether the target lies inside the sorted half; if so search there, otherwise search the other half."],
       {"summary": "Binary search; decide which half is sorted and whether the target falls inside it.", "time": "O(log n)", "space": "O(1)"}),

    _p("top-k-frequent", "Top K Frequent Elements", "Medium", ["Hash map", "Heap", "Bucket sort"],
       "<p>Given an integer array <code>nums</code> and an integer <code>k</code>, return the <code>k</code> most frequent elements in any order. The answer is guaranteed to be unique.</p>",
       [{"input": "nums = [1,1,1,2,2,3], k = 2", "output": "[1, 2]"}],
       ["1 ≤ k ≤ number of distinct elements"],
       "topKFrequent", "top_k_frequent",
       [("nums", "number[]", "List[int]"), ("k", "number", "int")], ("number[]", "List[int]"),
       [([[1, 1, 1, 2, 2, 3], 2], [1, 2]), ([[1], 1], [1]), ([[4, 4, 5, 5, 5, 6], 1], [5]), ([[-1, -1, 2, 2, 2, 3, 3, 3, 3], 2], [3, 2])],
       ["First count frequencies with a hash map.",
        "A heap of size k gives O(n log k). Bucketing numbers by frequency gives O(n)."],
       {"summary": "Count with a hash map, then bucket by frequency (or keep a size-k min-heap).", "time": "O(n)", "space": "O(n)"},
       compare="unordered"),

    _p("number-of-islands", "Number of Islands", "Medium", ["Graphs", "BFS / DFS", "Matrix"],
       "<p>Given a grid of <code>\"1\"</code> (land) and <code>\"0\"</code> (water), return the number of islands. An island is land connected horizontally or vertically.</p>",
       [{"input": "grid = [[\"1\",\"1\",\"0\"],[\"0\",\"1\",\"0\"],[\"0\",\"0\",\"1\"]]", "output": "2"}],
       ["1 ≤ rows, cols ≤ 300"],
       "numIslands", "num_islands",
       [("grid", "string[][]", "List[List[str]]")], ("number", "int"),
       [([[["1", "1", "0"], ["0", "1", "0"], ["0", "0", "1"]]], 2),
        ([[["1", "1", "1", "1", "0"], ["1", "1", "0", "1", "0"], ["1", "1", "0", "0", "0"], ["0", "0", "0", "0", "0"]]], 1),
        ([[["1", "1", "0", "0", "0"], ["1", "1", "0", "0", "0"], ["0", "0", "1", "0", "0"], ["0", "0", "0", "1", "1"]]], 3),
        ([[["0"]]], 0), ([[["1", "0", "1", "0", "1"]]], 3)],
       ["Every time you find unvisited land, you have found a new island. Then what?",
        "Flood-fill from that cell with DFS or BFS, marking all connected land as visited."],
       {"summary": "Scan the grid; on unvisited land, increment the count and flood-fill its island.", "time": "O(rows · cols)", "space": "O(rows · cols)"}),

    _p("coin-change", "Coin Change", "Medium", ["Dynamic programming"],
       "<p>Given coin denominations <code>coins</code> and an <code>amount</code>, return the fewest coins needed to make that amount, or <code>-1</code> if it cannot be made. You have unlimited coins of each kind.</p>",
       [{"input": "coins = [1, 2, 5], amount = 11", "output": "3", "explanation": "5 + 5 + 1"},
        {"input": "coins = [2], amount = 3", "output": "-1"}],
       ["1 ≤ coins.length ≤ 12", "0 ≤ amount ≤ 10⁴"],
       "coinChange", "coin_change",
       [("coins", "number[]", "List[int]"), ("amount", "number", "int")], ("number", "int"),
       [([[1, 2, 5], 11], 3), ([[2], 3], -1), ([[1], 0], 0), ([[186, 419, 83, 408], 6249], 20), ([[2, 5, 10, 1], 27], 4), ([[3, 7], 5], -1)],
       ["Greedy (largest coin first) fails for some coin systems. Think about smaller amounts first.",
        "dp[a] = 1 + min(dp[a − c]) over every coin c ≤ a."],
       {"summary": "Bottom-up DP over amounts 0..amount; each amount takes the best of (amount − coin) plus one.", "time": "O(amount · coins)", "space": "O(amount)"}),

    _p("daily-temperatures", "Daily Temperatures", "Medium", ["Monotonic stack"],
       "<p>Given daily <code>temperatures</code>, return an array where <code>answer[i]</code> is the number of days until a warmer temperature. Use <code>0</code> if no warmer day comes.</p>",
       [{"input": "temperatures = [73,74,75,71,69,72,76,73]", "output": "[1,1,4,2,1,1,0,0]"}],
       ["1 ≤ temperatures.length ≤ 10⁵"],
       "dailyTemperatures", "daily_temperatures",
       [("temperatures", "number[]", "List[int]")], ("number[]", "List[int]"),
       [([[73, 74, 75, 71, 69, 72, 76, 73]], [1, 1, 4, 2, 1, 1, 0, 0]), ([[30, 40, 50, 60]], [1, 1, 1, 0]),
        ([[30, 60, 90]], [1, 1, 0]), ([[90, 80, 70]], [0, 0, 0]), ([[55]], [0])],
       ["Days still waiting for a warmer day form a decreasing sequence.",
        "Keep a stack of indices with decreasing temperatures; a warmer day resolves everything colder on top."],
       {"summary": "Monotonic decreasing stack of indices; pop and fill answers when a warmer day arrives.", "time": "O(n)", "space": "O(n)"}),

    _p("course-schedule", "Course Schedule", "Medium", ["Graphs", "Topological sort"],
       "<p>There are <code>numCourses</code> courses labelled 0 to n − 1. <code>prerequisites[i] = [a, b]</code> means you must take <code>b</code> before <code>a</code>.</p>"
       "<p>Return <code>true</code> if it is possible to finish every course.</p>",
       [{"input": "numCourses = 2, prerequisites = [[1,0]]", "output": "true"},
        {"input": "numCourses = 2, prerequisites = [[1,0],[0,1]]", "output": "false", "explanation": "A cycle."}],
       ["1 ≤ numCourses ≤ 2000"],
       "canFinish", "can_finish",
       [("numCourses", "number", "int"), ("prerequisites", "number[][]", "List[List[int]]")], ("boolean", "bool"),
       [([2, [[1, 0]]], True), ([2, [[1, 0], [0, 1]]], False), ([3, []], True),
        ([4, [[1, 0], [2, 1], [3, 2]]], True), ([3, [[0, 1], [1, 2], [2, 0]]], False), ([5, [[1, 4], [2, 4], [3, 1], [3, 2]]], True)],
       ["This is cycle detection in a directed graph.",
        "Kahn's algorithm: repeatedly take courses with no remaining prerequisites. If you take all of them, there is no cycle."],
       {"summary": "Build the graph and in-degrees; BFS from zero in-degree nodes and check every node is processed.", "time": "O(V + E)", "space": "O(V + E)"}),

    _p("word-break", "Word Break", "Medium", ["Dynamic programming", "Strings"],
       "<p>Given a string <code>s</code> and a dictionary <code>wordDict</code>, return <code>true</code> if <code>s</code> can be split into a sequence of dictionary words. Words may be reused.</p>",
       [{"input": "s = \"leetcode\", wordDict = [\"leet\",\"code\"]", "output": "true"},
        {"input": "s = \"catsandog\", wordDict = [\"cats\",\"dog\",\"sand\",\"and\",\"cat\"]", "output": "false"}],
       ["1 ≤ s.length ≤ 300"],
       "wordBreak", "word_break",
       [("s", "string", "str"), ("wordDict", "string[]", "List[str]")], ("boolean", "bool"),
       [(["leetcode", ["leet", "code"]], True), (["catsandog", ["cats", "dog", "sand", "and", "cat"]], False),
        (["applepenapple", ["apple", "pen"]], True), (["aaaaaaa", ["aaaa", "aaa"]], True), (["ab", ["a"]], False)],
       ["Can the prefix ending at position i be built from words?",
        "dp[i] is true if some j < i has dp[j] true and s[j:i] is a word."],
       {"summary": "DP over prefix lengths with a set of words for O(1) membership checks.", "time": "O(n²)", "space": "O(n)"}),

    _p("kth-largest", "Kth Largest Element in an Array", "Medium", ["Heap", "Quickselect"],
       "<p>Given an integer array <code>nums</code> and an integer <code>k</code>, return the k-th largest element (in sorted order, not the k-th distinct).</p>",
       [{"input": "nums = [3,2,1,5,6,4], k = 2", "output": "5"}],
       ["1 ≤ k ≤ nums.length ≤ 10⁵"],
       "findKthLargest", "find_kth_largest",
       [("nums", "number[]", "List[int]"), ("k", "number", "int")], ("number", "int"),
       [([[3, 2, 1, 5, 6, 4], 2], 5), ([[3, 2, 3, 1, 2, 4, 5, 5, 6], 4], 4), ([[1], 1], 1), ([[7, 7, 7], 2], 7), ([[-1, -5, 0], 3], -5)],
       ["Sorting works in O(n log n). Can you avoid sorting everything?",
        "Keep a min-heap of size k, or use quickselect for average O(n)."],
       {"summary": "Min-heap of the k largest seen so far; the root is the answer. Quickselect averages O(n).", "time": "O(n log k)", "space": "O(k)"}),

    _p("trapping-rain-water", "Trapping Rain Water", "Hard", ["Two pointers", "Arrays"],
       "<p>Given <code>height</code>, an elevation map where each bar is 1 unit wide, compute how much rain water it traps.</p>",
       [{"input": "height = [0,1,0,2,1,0,1,3,2,1,2,1]", "output": "6"}, {"input": "height = [4,2,0,3,2,5]", "output": "9"}],
       ["1 ≤ height.length ≤ 2 · 10⁴"],
       "trap", "trap",
       [("height", "number[]", "List[int]")], ("number", "int"),
       [([[0, 1, 0, 2, 1, 0, 1, 3, 2, 1, 2, 1]], 6), ([[4, 2, 0, 3, 2, 5]], 9), ([[1]], 0), ([[3, 0, 3]], 3), ([[5, 4, 1, 2]], 1), ([[0, 0, 0]], 0)],
       ["Water above bar i = min(tallest bar to the left, tallest to the right) − height[i].",
        "Two pointers: move the side with the smaller max, because that side's water level is already decided."],
       {"summary": "Two pointers with running left and right maxima; always advance the lower side.", "time": "O(n)", "space": "O(1)"}),

    _p("min-window-substring", "Minimum Window Substring", "Hard", ["Sliding window", "Hash map"],
       "<p>Given strings <code>s</code> and <code>t</code>, return the shortest substring of <code>s</code> that contains every character of <code>t</code>, including duplicates. Return <code>\"\"</code> if there is none. The answer is unique.</p>",
       [{"input": "s = \"ADOBECODEBANC\", t = \"ABC\"", "output": "\"BANC\""}, {"input": "s = \"a\", t = \"aa\"", "output": "\"\""}],
       ["1 ≤ s.length, t.length ≤ 10⁵"],
       "minWindow", "min_window",
       [("s", "string", "str"), ("t", "string", "str")], ("string", "str"),
       [(["ADOBECODEBANC", "ABC"], "BANC"), (["a", "a"], "a"), (["a", "aa"], ""), (["ab", "b"], "b"), (["aaflslflsldkalskaaa", "aaa"], "aaa")],
       ["Expand the right edge until the window is valid, then shrink from the left while it stays valid.",
        "Track how many required characters are currently satisfied so the validity check is O(1)."],
       {"summary": "Sliding window with need/have counts; record the smallest valid window while shrinking.", "time": "O(|s| + |t|)", "space": "O(alphabet)"}),

    _p("lis", "Longest Increasing Subsequence", "Medium", ["Dynamic programming", "Binary search"],
       "<p>Given an integer array <code>nums</code>, return the length of the longest strictly increasing subsequence.</p>",
       [{"input": "nums = [10,9,2,5,3,7,101,18]", "output": "4", "explanation": "[2,3,7,101]"}],
       ["1 ≤ nums.length ≤ 2500"],
       "lengthOfLIS", "length_of_lis",
       [("nums", "number[]", "List[int]")], ("number", "int"),
       [([[10, 9, 2, 5, 3, 7, 101, 18]], 4), ([[0, 1, 0, 3, 2, 3]], 4), ([[7, 7, 7, 7]], 1), ([[1]], 1), ([[4, 10, 4, 3, 8, 9]], 3)],
       ["O(n²) DP: dp[i] is the longest subsequence ending at i.",
        "For O(n log n), keep the smallest possible tail for every length and binary-search where each number goes."],
       {"summary": "Patience sorting: maintain minimal tails per length, replacing with binary search.", "time": "O(n log n)", "space": "O(n)"}),
]

_BY_ID = {p["id"]: p for p in PROBLEMS}


def list_problems():
    return [{"id": p["id"], "title": p["title"], "difficulty": p["difficulty"], "topics": p["topics"]} for p in PROBLEMS]


def get_problem(problem_id):
    return _BY_ID.get(problem_id)
