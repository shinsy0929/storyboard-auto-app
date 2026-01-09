import re
from typing import Tuple, List


KOREAN_FILLER_WORDS = [
    "음", "어", "그", "저", "뭐", "이제", "그래서", "그러니까", 
    "아니", "근데", "그냥", "막", "진짜", "완전", "약간",
    "일단", "우선", "사실", "솔직히", "개인적으로"
]

REDUNDANT_EXPRESSIONS = [
    (r'그리고\s+그리고', '그리고'),
    (r'그래서\s+그래서', '그래서'),
    (r'그런데\s+그런데', '그런데'),
    (r'또한\s+또한', '또한'),
    (r'즉\s+즉', '즉'),
    (r'따라서\s+따라서', '따라서'),
]

SPELLING_CORRECTIONS = {
    '되요': '돼요',
    '됬': '됐',
    '돼었': '됐',
    '되었었': '됐었',
    '되여': '돼요',
    '되어요': '돼요',
    '되어서': '돼서',
    '되어야': '돼야',
    '되어도': '돼도',
    '되어지': '돼지',
    '되어진': '된',
    '되어질': '될',
    '됩니다': '됩니다',
    '안되': '안 돼',
    '안돼요': '안 돼요',
    '왜냐면': '왜냐하면',
    '어떻게': '어떻게',
    '어떻해': '어떻게 해',
    '어떡해': '어떡해',
    '어떡하지': '어떡하지',
    '뭘까': '뭘까',
    '뭔가': '뭔가',
    '뭔지': '뭔지',
    '갈께': '갈게',
    '할께': '할게',
    '볼께': '볼게',
    '줄께': '줄게',
    '올께': '올게',
    '먹을께': '먹을게',
    '않되': '안 되',
    '웬지': '왠지',
    '왠만하면': '웬만하면',
    '희안': '희한',
    '어의없': '어이없',
    '몇일': '며칠',
    '설레임': '설렘',
    '금새': '금세',
    '일찌기': '일찍이',
    '오랫만': '오랜만',
    '어느새': '어느새',
    '곰곰히': '곰곰이',
    '빈번히': '빈번히',
    '어떻게하면': '어떻게 하면',
}


def normalize_whitespace(text: str) -> str:
    """Normalize whitespace: multiple spaces to single, trim lines."""
    text = re.sub(r'[ \t]+', ' ', text)
    lines = text.split('\n')
    lines = [line.strip() for line in lines]
    text = '\n'.join(lines)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def correct_spelling(text: str) -> Tuple[str, List[Tuple[str, str]]]:
    """Apply rule-based Korean spelling corrections."""
    changes = []
    result = text
    
    for wrong, correct in SPELLING_CORRECTIONS.items():
        if wrong in result:
            result = result.replace(wrong, correct)
            changes.append((wrong, correct))
    
    return result, changes


def remove_filler_words(text: str) -> Tuple[str, List[str]]:
    """Remove common Korean filler words at sentence boundaries."""
    removed = []
    result = text
    
    for filler in KOREAN_FILLER_WORDS:
        pattern = rf'(?:^|[.!?]\s+){filler}[,\s]+'
        if re.search(pattern, result, re.IGNORECASE):
            result = re.sub(pattern, lambda m: m.group(0).replace(filler, '').strip() + ' ', result)
            removed.append(filler)
    
    return result, removed


def remove_redundant_expressions(text: str) -> str:
    """Remove redundant repeated expressions."""
    result = text
    for pattern, replacement in REDUNDANT_EXPRESSIONS:
        result = re.sub(pattern, replacement, result)
    return result


def refine_text_local(original_text: str) -> Tuple[str, dict]:
    """
    Refine Korean text using local rule-based algorithms.
    
    Returns:
        Tuple of (refined_text, metadata)
        metadata contains: spelling_changes, removed_fillers, whitespace_normalized
    """
    metadata = {
        'spelling_changes': [],
        'removed_fillers': [],
        'whitespace_normalized': False
    }
    
    result = original_text
    
    result, spelling_changes = correct_spelling(result)
    metadata['spelling_changes'] = spelling_changes
    
    result, removed_fillers = remove_filler_words(result)
    metadata['removed_fillers'] = removed_fillers
    
    result = remove_redundant_expressions(result)
    
    original_whitespace = result
    result = normalize_whitespace(result)
    metadata['whitespace_normalized'] = (result != original_whitespace)
    
    return result, metadata


def get_diff_tokens(original: str, refined: str) -> List[dict]:
    """
    Compare original and refined text, return list of tokens with change status.
    
    Returns list of dicts: {'text': str, 'changed': bool, 'type': 'same'|'removed'|'added'}
    """
    import difflib
    
    original_words = original.split()
    refined_words = refined.split()
    
    matcher = difflib.SequenceMatcher(None, original_words, refined_words)
    
    tokens = []
    
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            for word in original_words[i1:i2]:
                tokens.append({'text': word, 'changed': False, 'type': 'same'})
        elif tag == 'replace':
            for word in original_words[i1:i2]:
                tokens.append({'text': word, 'changed': True, 'type': 'removed'})
            for word in refined_words[j1:j2]:
                tokens.append({'text': word, 'changed': True, 'type': 'added'})
        elif tag == 'delete':
            for word in original_words[i1:i2]:
                tokens.append({'text': word, 'changed': True, 'type': 'removed'})
        elif tag == 'insert':
            for word in refined_words[j1:j2]:
                tokens.append({'text': word, 'changed': True, 'type': 'added'})
    
    return tokens


def generate_diff_html(original: str, refined: str) -> str:
    """Generate HTML showing differences between original and refined text."""
    import difflib
    
    original_lines = original.split('\n')
    refined_lines = refined.split('\n')
    
    html_parts = [
        "<div style='font-family: monospace; background-color: #f5f5f5; padding: 15px; border-radius: 5px; max-height: 400px; overflow-y: auto;'>"
    ]
    
    matcher = difflib.SequenceMatcher(None, original_lines, refined_lines)
    
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            for line in original_lines[i1:i2]:
                escaped = line.replace('<', '&lt;').replace('>', '&gt;')
                html_parts.append(f"<div style='padding: 2px 5px;'>&nbsp;&nbsp;{escaped}</div>")
        elif tag == 'replace':
            for line in original_lines[i1:i2]:
                escaped = line.replace('<', '&lt;').replace('>', '&gt;')
                html_parts.append(f"<div style='background-color: #ffcdd2; padding: 2px 5px; text-decoration: line-through;'>- {escaped}</div>")
            for line in refined_lines[j1:j2]:
                escaped = line.replace('<', '&lt;').replace('>', '&gt;')
                html_parts.append(f"<div style='background-color: #c8e6c9; padding: 2px 5px;'>+ {escaped}</div>")
        elif tag == 'delete':
            for line in original_lines[i1:i2]:
                escaped = line.replace('<', '&lt;').replace('>', '&gt;')
                html_parts.append(f"<div style='background-color: #ffcdd2; padding: 2px 5px; text-decoration: line-through;'>- {escaped}</div>")
        elif tag == 'insert':
            for line in refined_lines[j1:j2]:
                escaped = line.replace('<', '&lt;').replace('>', '&gt;')
                html_parts.append(f"<div style='background-color: #c8e6c9; padding: 2px 5px;'>+ {escaped}</div>")
    
    html_parts.append("</div>")
    
    return ''.join(html_parts)


def escape_html(text: str) -> str:
    """Escape HTML special characters."""
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def generate_highlighted_text(original: str, refined: str) -> str:
    """Generate HTML with changed words highlighted in red, preserving line breaks.
    
    Uses SequenceMatcher to align lines first, then diff words within matched lines.
    All text is HTML-escaped for security.
    """
    import difflib
    
    original_lines = original.split('\n')
    refined_lines = refined.split('\n')
    
    result_parts = []
    
    line_matcher = difflib.SequenceMatcher(None, original_lines, refined_lines)
    
    for tag, i1, i2, j1, j2 in line_matcher.get_opcodes():
        if tag == 'equal':
            for line in refined_lines[j1:j2]:
                result_parts.append(escape_html(line))
        elif tag == 'replace':
            for orig_line, ref_line in zip(original_lines[i1:i2], refined_lines[j1:j2]):
                orig_words = orig_line.split()
                ref_words = ref_line.split()
                word_matcher = difflib.SequenceMatcher(None, orig_words, ref_words)
                line_parts = []
                
                for wtag, wi1, wi2, wj1, wj2 in word_matcher.get_opcodes():
                    if wtag == 'equal':
                        for word in ref_words[wj1:wj2]:
                            line_parts.append(escape_html(word))
                    elif wtag in ('replace', 'insert'):
                        for word in ref_words[wj1:wj2]:
                            line_parts.append(f"<span style='color: red; font-weight: bold;'>{escape_html(word)}</span>")
                
                result_parts.append(' '.join(line_parts))
            
            extra_refined = refined_lines[j1 + (i2 - i1):j2]
            for line in extra_refined:
                result_parts.append(f"<span style='color: red; font-weight: bold;'>{escape_html(line)}</span>")
        elif tag == 'insert':
            for line in refined_lines[j1:j2]:
                result_parts.append(f"<span style='color: red; font-weight: bold;'>{escape_html(line)}</span>")
    
    return '<br>'.join(result_parts)
