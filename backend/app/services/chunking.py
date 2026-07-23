import tiktoken

_encoding = tiktoken.get_encoding("cl100k_base")

CHUNK_TOKENS = 600
OVERLAP_TOKENS = 100


def _split_paragraphs(text: str) -> list[str]:
    return [p.strip() for p in text.split("\n\n") if p.strip()]


def _split_long_paragraph(tokens: list[int], chunk_tokens: int, overlap_tokens: int) -> list[list[int]]:
    """A single paragraph that alone exceeds chunk_tokens: slide a window over
    its tokens directly, since we can't keep it whole."""
    pieces: list[list[int]] = []
    start = 0
    step = chunk_tokens - overlap_tokens
    while start < len(tokens):
        pieces.append(tokens[start : start + chunk_tokens])
        if start + chunk_tokens >= len(tokens):
            break
        start += step
    return pieces


_PARAGRAPH_SEP_TOKENS = _encoding.encode("\n\n")


def chunk_text(text: str, chunk_tokens: int = CHUNK_TOKENS, overlap_tokens: int = OVERLAP_TOKENS) -> list[str]:
    paragraphs = _split_paragraphs(text)
    if not paragraphs:
        return []

    chunks: list[list[int]] = []
    current: list[int] = []

    for para in paragraphs:
        para_tokens = _encoding.encode(para)

        if len(para_tokens) > chunk_tokens:
            if current:
                chunks.append(current)
                current = []
            chunks.extend(_split_long_paragraph(para_tokens, chunk_tokens, overlap_tokens))
            continue

        # Re-insert the paragraph separator lost when we joined on "\n\n" and
        # encoded each paragraph independently — otherwise decoded chunks run
        # paragraphs together with no break.
        addition = _PARAGRAPH_SEP_TOKENS + para_tokens if current else para_tokens
        if current and len(current) + len(addition) > chunk_tokens:
            chunks.append(current)
            # start the new chunk with the overlap tail of the previous one
            current = current[-overlap_tokens:] if overlap_tokens < len(current) else []
            addition = _PARAGRAPH_SEP_TOKENS + para_tokens if current else para_tokens
        current = current + addition

    if current:
        chunks.append(current)

    return [_encoding.decode(c).strip() for c in chunks if c]
