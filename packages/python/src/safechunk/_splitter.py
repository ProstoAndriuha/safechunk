"""Core text chunking engine for safechunk."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Literal, Optional

from ._grapheme import cp_len, segment_graphemes

Target = Literal["telegram", "whatsapp", "discord", "llm"]
Format = Literal["plain", "markdown", "html"]

TARGET_LIMITS: dict[Target, int] = {
    "telegram": 4096,
    "whatsapp": 4096,
    "discord": 2000,
    "llm": 4000,
}

_VALID_TARGETS = ("telegram", "whatsapp", "discord", "llm")
_VALID_FORMATS = ("plain", "markdown", "html")

_VOID_HTML_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)

_PRESERVE_INDENT_HTML_TAGS = frozenset({"pre", "code"})

_FENCE_OPEN_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE_RE = re.compile(r"^[ ]{0,3}(`+|~+)[ \t]*$")
_HTML_CLOSE_RE = re.compile(r"^</([A-Za-z][A-Za-z0-9:-]*)[ \t\r\n]*>")
_HTML_TAG_START_RE = re.compile(r"^<([A-Za-z][A-Za-z0-9:-]*)(?=[\s/>])")
_HTML_ENTITY_RE = re.compile(
    r"^&(?:[A-Za-z][A-Za-z0-9]{1,31}|#[0-9]{1,7}|#x[0-9A-Fa-f]{1,6});"
)


@dataclass(frozen=True)
class _Token:
    kind: str  # CLUSTER | FENCE_OPEN | FENCE_CLOSE | HTML_ATOMIC | HTML_OPEN | HTML_CLOSE
    raw: str
    cp_len: int
    fence_char: str = ""
    fence_len: int = 0
    open_prefix: str = ""
    close_line: str = ""
    tag_name: str = ""


@dataclass
class _HtmlEntry:
    tag_name: str
    raw_open: str
    inherited: bool
    has_content: bool


@dataclass
class _FenceState:
    open_prefix: str
    close_line: str
    inherited: bool
    has_content: bool


@dataclass
class _OpenState:
    fence: Optional[_FenceState]
    html_stack: list[_HtmlEntry]

    def clone(self) -> _OpenState:
        fence_copy = (
            _FenceState(
                open_prefix=self.fence.open_prefix,
                close_line=self.fence.close_line,
                inherited=self.fence.inherited,
                has_content=self.fence.has_content,
            )
            if self.fence is not None
            else None
        )
        stack_copy = [
            _HtmlEntry(
                tag_name=e.tag_name,
                raw_open=e.raw_open,
                inherited=e.inherited,
                has_content=e.has_content,
            )
            for e in self.html_stack
        ]
        return _OpenState(fence=fence_copy, html_stack=stack_copy)

    def as_inherited(self) -> _OpenState:
        fence_copy = (
            _FenceState(
                open_prefix=self.fence.open_prefix,
                close_line=self.fence.close_line,
                inherited=True,
                has_content=True,
            )
            if self.fence is not None
            else None
        )
        stack_copy = [
            _HtmlEntry(
                tag_name=e.tag_name,
                raw_open=e.raw_open,
                inherited=True,
                has_content=True,
            )
            for e in self.html_stack
        ]
        return _OpenState(fence=fence_copy, html_stack=stack_copy)

    def preserve_indent(self) -> bool:
        if self.fence is not None:
            return True
        return any(e.tag_name in _PRESERVE_INDENT_HTML_TAGS for e in self.html_stack)

    def has_empty_new_wrapper(self) -> bool:
        if self.fence is not None and not self.fence.inherited and not self.fence.has_content:
            return True
        for entry in self.html_stack:
            if not entry.inherited and not entry.has_content:
                return True
        return False

    def reopen_prefix(self) -> str:
        parts: list[str] = []
        if self.fence is not None:
            parts.append(self.fence.open_prefix)
        for entry in self.html_stack:
            parts.append(entry.raw_open)
        return "".join(parts)

    def close_suffix(self, body_ends_with_nl: bool) -> str:
        parts: list[str] = []
        for entry in reversed(self.html_stack):
            parts.append(f"</{entry.tag_name}>")
        if self.fence is not None:
            if body_ends_with_nl:
                parts.append(self.fence.close_line)
            else:
                parts.append("\n" + self.fence.close_line)
        return "".join(parts)

    def close_len(self, body_ends_with_nl: bool) -> int:
        total = 0
        for entry in self.html_stack:
            total += 3 + len(entry.tag_name)
        if self.fence is not None:
            total += len(self.fence.close_line)
            if not body_ends_with_nl:
                total += 1
        return total


def _is_newline(tok: _Token) -> bool:
    return tok.kind == "CLUSTER" and tok.raw in ("\n", "\r\n")


def _is_horiz_ws(tok: _Token) -> bool:
    return tok.kind == "CLUSTER" and tok.raw in (" ", "\t")


def _is_any_ws(tok: _Token) -> bool:
    return tok.kind == "CLUSTER" and (tok.raw in (" ", "\t", "\n", "\r\n") or tok.raw.isspace())


def _is_sentence_punct(tok: _Token) -> bool:
    return tok.kind == "CLUSTER" and tok.raw in (".", "!", "?")


def _clusters_to_tokens(text: str) -> list[_Token]:
    return [_Token(kind="CLUSTER", raw=c.text, cp_len=c.cp_len) for c in segment_graphemes(text)]


def _split_lines_keepends(text: str) -> list[tuple[str, str]]:
    lines: list[tuple[str, str]] = []
    n = len(text)
    start = 0
    i = 0
    while i < n:
        if text[i] == "\r":
            if i + 1 < n and text[i + 1] == "\n":
                lines.append((text[start:i], "\r\n"))
                i += 2
                start = i
                continue
            lines.append((text[start:i], "\r"))
            i += 1
            start = i
            continue
        if text[i] == "\n":
            lines.append((text[start:i], "\n"))
            i += 1
            start = i
            continue
        i += 1
    if start < n:
        lines.append((text[start:n], ""))
    return lines


def _tokenize_markdown(text: str) -> list[_Token]:
    tokens: list[_Token] = []
    active_char: Optional[str] = None
    active_len = 0

    for body, ending in _split_lines_keepends(text):
        if active_char is None:
            m = _FENCE_OPEN_RE.match(body)
            if m is not None:
                marker = m.group(1)
                info = m.group(2)
                if not (marker[0] == "`" and "`" in info):
                    raw = body + ending
                    open_prefix = body + (ending if ending else "\n")
                    tokens.append(
                        _Token(
                            kind="FENCE_OPEN",
                            raw=raw,
                            cp_len=cp_len(raw),
                            fence_char=marker[0],
                            fence_len=len(marker),
                            open_prefix=open_prefix,
                            close_line=marker[0] * len(marker),
                        )
                    )
                    active_char = marker[0]
                    active_len = len(marker)
                    continue
        else:
            m = _FENCE_CLOSE_RE.match(body)
            if m is not None:
                marker = m.group(1)
                if marker[0] == active_char and len(marker) >= active_len:
                    raw = body + ending
                    if tokens and _is_newline(tokens[-1]):
                        prev_nl = tokens.pop()
                        raw = prev_nl.raw + raw
                    tokens.append(
                        _Token(
                            kind="FENCE_CLOSE",
                            raw=raw,
                            cp_len=cp_len(raw),
                        )
                    )
                    active_char = None
                    active_len = 0
                    continue

        tokens.extend(_clusters_to_tokens(body + ending))

    return tokens


def _find_tag_end(text: str, start: int) -> int:
    n = len(text)
    i = start + 1
    quote: Optional[str] = None
    while i < n:
        ch = text[i]
        if quote is not None:
            if ch == quote:
                quote = None
        else:
            if ch == '"' or ch == "'":
                quote = ch
            elif ch == ">":
                return i
        i += 1
    return -1


def _tokenize_html(text: str) -> list[_Token]:
    tokens: list[_Token] = []
    n = len(text)
    i = 0
    plain_start = 0

    def flush_plain(end: int) -> None:
        nonlocal plain_start
        if end > plain_start:
            tokens.extend(_clusters_to_tokens(text[plain_start:end]))
        plain_start = end

    while i < n:
        ch = text[i]
        if ch == "<":
            if text.startswith("<!--", i):
                end_idx = text.find("-->", i + 4)
                if end_idx != -1:
                    flush_plain(i)
                    raw = text[i : end_idx + 3]
                    tokens.append(_Token(kind="HTML_ATOMIC", raw=raw, cp_len=cp_len(raw)))
                    i = end_idx + 3
                    plain_start = i
                    continue
            elif i + 1 < n and text[i + 1] in ("!", "?"):
                gt = _find_tag_end(text, i)
                if gt != -1:
                    flush_plain(i)
                    raw = text[i : gt + 1]
                    tokens.append(_Token(kind="HTML_ATOMIC", raw=raw, cp_len=cp_len(raw)))
                    i = gt + 1
                    plain_start = i
                    continue
            else:
                close_m = _HTML_CLOSE_RE.match(text[i:])
                if close_m is not None:
                    flush_plain(i)
                    raw = close_m.group(0)
                    tag_name = close_m.group(1).lower()
                    tokens.append(
                        _Token(kind="HTML_CLOSE", raw=raw, cp_len=cp_len(raw), tag_name=tag_name)
                    )
                    i += len(raw)
                    plain_start = i
                    continue

                open_m = _HTML_TAG_START_RE.match(text[i:])
                if open_m is not None:
                    gt = _find_tag_end(text, i)
                    if gt != -1:
                        flush_plain(i)
                        raw = text[i : gt + 1]
                        tag_name = open_m.group(1).lower()
                        is_self_closing = raw[:-1].rstrip().endswith("/")
                        if is_self_closing or tag_name in _VOID_HTML_TAGS:
                            tokens.append(_Token(kind="HTML_ATOMIC", raw=raw, cp_len=cp_len(raw)))
                        else:
                            tokens.append(
                                _Token(
                                    kind="HTML_OPEN",
                                    raw=raw,
                                    cp_len=cp_len(raw),
                                    tag_name=tag_name,
                                )
                            )
                        i = gt + 1
                        plain_start = i
                        continue
            i += 1
            continue

        if ch == "&":
            ent_m = _HTML_ENTITY_RE.match(text[i:])
            if ent_m is not None:
                flush_plain(i)
                raw = ent_m.group(0)
                tokens.append(_Token(kind="HTML_ATOMIC", raw=raw, cp_len=cp_len(raw)))
                i += len(raw)
                plain_start = i
                continue
            i += 1
            continue

        i += 1

    flush_plain(n)
    return tokens


def _tokenize(text: str, fmt: Format) -> list[_Token]:
    if fmt == "plain":
        return _clusters_to_tokens(text)
    if fmt == "markdown":
        return _tokenize_markdown(text)
    return _tokenize_html(text)


def _advance_state(state: _OpenState, tok: _Token) -> None:
    if tok.kind == "FENCE_OPEN":
        state.fence = _FenceState(
            open_prefix=tok.open_prefix,
            close_line=tok.close_line,
            inherited=False,
            has_content=False,
        )
    elif tok.kind == "FENCE_CLOSE":
        state.fence = None
    elif tok.kind == "HTML_OPEN":
        state.html_stack.append(
            _HtmlEntry(
                tag_name=tok.tag_name,
                raw_open=tok.raw,
                inherited=False,
                has_content=False,
            )
        )
    elif tok.kind == "HTML_CLOSE":
        for idx in range(len(state.html_stack) - 1, -1, -1):
            if state.html_stack[idx].tag_name == tok.tag_name:
                del state.html_stack[idx:]
                break
    elif tok.kind == "HTML_ATOMIC" or (tok.kind == "CLUSTER" and not _is_any_ws(tok)):
        if state.fence is not None:
            state.fence.has_content = True
        for entry in state.html_stack:
            entry.has_content = True


@dataclass
class _Candidate:
    tier: int
    end_idx: int
    next_start: int
    sep_tokens: list[_Token]
    state: _OpenState
    ends_with_nl: bool


def _prefix_end(
    tokens: list[_Token], start: int, prefix: str, budget: int, measure: Callable[[str], int]
) -> int:
    """Probe whole prefixes, then refine the window without measuring every grapheme."""
    def fits(end: int) -> bool:
        return measure(prefix + "".join(t.raw for t in tokens[start:end])) <= budget

    low = start
    high = min(len(tokens), start + budget)
    while fits(high):
        if high == len(tokens):
            return high
        low = high
        high = min(len(tokens), start + 2 * (high - start))
    while low + 1 < high:
        mid = (low + high) // 2
        if fits(mid):
            low = mid
        else:
            high = mid
    return low


def _compute_overlap_tokens(
    tokens: list[_Token],
    chunk_start: int,
    split_end: int,
    next_start: int,
    sep_tokens: list[_Token],
    overlap: int,
    preserve_indent: bool,
    max_body_budget: int,
    measure: Optional[Callable[[str], int]],
) -> list[_Token]:
    if overlap <= 0 or next_start >= len(tokens):
        return []

    first_orig_len = tokens[next_start].cp_len
    if measure is None and first_orig_len >= max_body_budget:
        return []

    collected: list[_Token] = []
    collected_len = 0
    suffix = ""
    idx = split_end - 1
    while idx >= chunk_start:
        tok = tokens[idx]
        if tok.kind != "CLUSTER":
            break
        if measure is None:
            collected_len += tok.cp_len
        else:
            suffix = tok.raw + suffix
            collected_len = measure(suffix)
        if collected_len > overlap:
            break
        collected.append(tok)
        idx -= 1

    if not collected:
        return []

    collected.reverse()

    slice_start_idx = idx + 1
    if slice_start_idx > chunk_start:
        prev_tok = tokens[slice_start_idx - 1]
        if prev_tok.kind == "CLUSTER" and not _is_any_ws(prev_tok) and not _is_any_ws(collected[0]):
            ws_pos = -1
            for j, t in enumerate(collected):
                if _is_any_ws(t):
                    ws_pos = j
                    break
            if ws_pos != -1:
                collected = collected[ws_pos:]
            else:
                return []

    while collected and _is_newline(collected[0]):
        collected.pop(0)
    if not preserve_indent:
        while collected and _is_horiz_ws(collected[0]):
            collected.pop(0)

    if not collected:
        return []

    sep_to_use = sep_tokens[:1] if (not preserve_indent and sep_tokens and all(_is_horiz_ws(t) for t in sep_tokens)) else sep_tokens
    combined = collected + sep_to_use
    if measure is not None:
        # Trimming a prefix can change tokenization. The next pass checks the
        # full chunk, including the separator, markup and new content.
        return combined if measure("".join(t.raw for t in collected)) <= overlap else []
    combined_len = sum(t.cp_len for t in combined)
    if combined_len + first_orig_len > max_body_budget:
        return []

    return combined


def _validate_options(
    max_size: Optional[int],
    target: Optional[Target],
    fmt: Format,
    overlap: int,
) -> int:
    if target is not None and target not in _VALID_TARGETS:
        raise ValueError(f"Invalid target: {target!r}. Expected one of {_VALID_TARGETS}.")

    if fmt not in _VALID_FORMATS:
        raise ValueError(f"Invalid format: {fmt!r}. Expected one of {_VALID_FORMATS}.")

    if max_size is not None:
        if isinstance(max_size, bool) or not isinstance(max_size, int) or max_size <= 0:
            raise ValueError(f"max_size must be a positive integer, got {max_size!r}.")
        effective_max_size = max_size
    elif target is not None:
        effective_max_size = TARGET_LIMITS[target]
    else:
        effective_max_size = TARGET_LIMITS["llm"]

    if isinstance(overlap, bool) or not isinstance(overlap, int) or overlap < 0:
        raise ValueError(f"overlap must be a non-negative integer, got {overlap!r}.")
    if overlap >= effective_max_size:
        raise ValueError(
            f"overlap ({overlap}) must be strictly less than effective max_size ({effective_max_size})."
        )

    return effective_max_size


def chunk(
    text: str,
    *,
    max_size: Optional[int] = None,
    target: Optional[Target] = None,
    format: Format = "plain",
    overlap: int = 0,
    length_fn: Optional[Callable[[str], int]] = None,
) -> list[str]:
    """Split text into chunks preserving document structure, markup, and Unicode graphemes."""
    effective_max_size = _validate_options(max_size, target, format, overlap)

    if length_fn is not None and not callable(length_fn):
        raise ValueError("length_fn must be callable.")

    def measure(value: str) -> int:
        if length_fn is None:
            return cp_len(value)
        size = length_fn(value)
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise ValueError("length_fn must return a non-negative integer.")
        return size

    if not text or not text.strip():
        return []

    if measure(text) <= effective_max_size:
        return [text]

    tokens = _tokenize(text, format)
    chunks: list[str] = []
    open_state = _OpenState(fence=None, html_stack=[])
    start = 0
    overlap_prefix_len = 0

    while start < len(tokens):
        if open_state.fence is None and not open_state.html_stack:
            if all(_is_any_ws(t) for t in tokens[start:]):
                break

        reopen_prefix = open_state.reopen_prefix()
        reopen_len = cp_len(reopen_prefix)
        end = len(tokens)
        if length_fn is None:
            fits = reopen_len + sum(t.cp_len for t in tokens[start:]) <= effective_max_size
        else:
            end = _prefix_end(tokens, start, reopen_prefix, effective_max_size, measure)
            fits = end == len(tokens)
        if fits:
            chunks.append(reopen_prefix + "".join(t.raw for t in tokens[start:]))
            break

        sim_state = open_state.as_inherited()
        used_len = reopen_len
        candidates: dict[int, list[_Candidate]] = {}

        def record(candidate: _Candidate) -> None:
            if length_fn is None:
                candidates[candidate.tier] = [candidate]
            else:
                candidates.setdefault(candidate.tier, []).append(candidate)

        has_non_ws = False
        min_next_start = start + overlap_prefix_len

        k = start
        n_tokens = len(tokens)
        while k < end:
            tok = tokens[k]
            if length_fn is None and used_len + tok.cp_len > effective_max_size:
                break

            _advance_state(sim_state, tok)
            used_len += tok.cp_len
            if tok.kind != "CLUSTER" or not _is_any_ws(tok):
                has_non_ws = True
            k += 1

            if k == n_tokens:
                record(_Candidate(
                    tier=1,
                    end_idx=k,
                    next_start=k,
                    sep_tokens=[],
                    state=sim_state.clone(),
                    ends_with_nl=_is_newline(tokens[k - 1]),
                ))
                break

            ends_with_nl = _is_newline(tokens[k - 1])
            if length_fn is None and used_len + sim_state.close_len(ends_with_nl) > effective_max_size:
                continue

            if sim_state.has_empty_new_wrapper():
                continue

            preserve_indent = sim_state.preserve_indent()
            if not preserve_indent and not has_non_ws:
                continue

            nxt = tokens[k]

            # Tier 1: Paragraph break
            if _is_newline(nxt) and k + 1 < n_tokens and _is_newline(tokens[k + 1]):
                if k + 2 > min_next_start:
                    record(_Candidate(
                        tier=1,
                        end_idx=k,
                        next_start=k + 2,
                        sep_tokens=tokens[k : k + 2],
                        state=sim_state.clone(),
                        ends_with_nl=ends_with_nl,
                    ))
                continue

            # Tier 2: Line break
            if _is_newline(nxt):
                if k + 1 > min_next_start:
                    record(_Candidate(
                        tier=2,
                        end_idx=k,
                        next_start=k + 1,
                        sep_tokens=tokens[k : k + 1],
                        state=sim_state.clone(),
                        ends_with_nl=ends_with_nl,
                    ))
                continue

            # Tier 3: Sentence boundary
            if _is_sentence_punct(tokens[k - 1]) and _is_horiz_ws(nxt):
                ns = k
                while ns < n_tokens and _is_horiz_ws(tokens[ns]):
                    ns += 1
                if ns > min_next_start:
                    record(_Candidate(
                        tier=3,
                        end_idx=k,
                        next_start=ns,
                        sep_tokens=tokens[k:ns],
                        state=sim_state.clone(),
                        ends_with_nl=ends_with_nl,
                    ))
                continue

            # Tier 4: Word boundary
            if _is_horiz_ws(nxt) and (has_non_ws or not preserve_indent):
                if not _is_horiz_ws(tokens[k - 1]):
                    ns = k
                    while ns < n_tokens and _is_horiz_ws(tokens[ns]):
                        ns += 1
                    if ns > min_next_start:
                        record(_Candidate(
                            tier=4,
                            end_idx=k,
                            next_start=ns,
                            sep_tokens=tokens[k:ns],
                            state=sim_state.clone(),
                            ends_with_nl=ends_with_nl,
                        ))
                    continue

            # Tier 5: Hard cut
            if k > min_next_start:
                record(_Candidate(
                    tier=5,
                    end_idx=k,
                    next_start=k,
                    sep_tokens=[],
                    state=sim_state.clone(),
                    ends_with_nl=ends_with_nl,
                ))

        chosen: Optional[_Candidate] = None
        for tier in (1, 2, 3, 4, 5):
            for candidate in reversed(candidates.get(tier, [])):
                if length_fn is not None:
                    # A tokenizer may merge across boundaries. Check the exact
                    # serialized output even when the raw prefix fit.
                    body = "".join(t.raw for t in tokens[start:candidate.end_idx])
                    suffix = candidate.state.close_suffix(candidate.ends_with_nl)
                    if measure(reopen_prefix + body + suffix) > effective_max_size:
                        continue
                chosen = candidate
                break
            if chosen is not None:
                break

        if chosen is None and length_fn is not None and overlap_prefix_len:
            # Retry without optional overlap before emitting an oversized atom.
            start += overlap_prefix_len
            overlap_prefix_len = 0
            continue

        if chosen is None:
            sim_state = open_state.as_inherited()
            end_idx = max(start + 1, min_next_start + 1)
            if end_idx > n_tokens:
                end_idx = n_tokens
            for idx in range(start, end_idx):
                _advance_state(sim_state, tokens[idx])
            while end_idx < n_tokens and sim_state.has_empty_new_wrapper():
                _advance_state(sim_state, tokens[end_idx])
                end_idx += 1
            chosen = _Candidate(
                tier=5,
                end_idx=end_idx,
                next_start=end_idx,
                sep_tokens=[],
                state=sim_state,
                ends_with_nl=_is_newline(tokens[end_idx - 1]),
            )

        body = "".join(t.raw for t in tokens[start : chosen.end_idx])
        close_suffix = chosen.state.close_suffix(chosen.ends_with_nl)
        chunks.append(reopen_prefix + body + close_suffix)

        next_open = chosen.state.as_inherited()
        next_start = chosen.next_start
        next_overlap_prefix_len = 0

        if overlap > 0 and next_start < n_tokens:
            next_reopen_len = cp_len(next_open.reopen_prefix())
            next_close_len = next_open.close_len(False)
            max_body_budget = effective_max_size - next_reopen_len - next_close_len
            overlap_tokens = _compute_overlap_tokens(
                tokens=tokens,
                chunk_start=start,
                split_end=chosen.end_idx,
                next_start=next_start,
                sep_tokens=chosen.sep_tokens,
                overlap=overlap,
                preserve_indent=next_open.preserve_indent(),
                max_body_budget=max_body_budget,
                measure=measure if length_fn is not None else None,
            )
            if overlap_tokens:
                next_overlap_prefix_len = len(overlap_tokens)
                tokens = tokens[:next_start] + overlap_tokens + tokens[next_start:]

        open_state = next_open
        start = next_start
        overlap_prefix_len = next_overlap_prefix_len

    return chunks
