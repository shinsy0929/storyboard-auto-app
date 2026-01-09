import os
import re
import json
from typing import Optional
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception
from openai import OpenAI

AI_INTEGRATIONS_OPENAI_API_KEY = os.environ.get("AI_INTEGRATIONS_OPENAI_API_KEY")
AI_INTEGRATIONS_OPENAI_BASE_URL = os.environ.get("AI_INTEGRATIONS_OPENAI_BASE_URL")

# the newest OpenAI model is "gpt-5" which was released August 7, 2025.
# do not change this unless explicitly requested by the user
openai_client = OpenAI(
    api_key=AI_INTEGRATIONS_OPENAI_API_KEY,
    base_url=AI_INTEGRATIONS_OPENAI_BASE_URL
)


def is_rate_limit_error(exception: BaseException) -> bool:
    """Check if the exception is a rate limit or quota violation error."""
    error_msg = str(exception)
    return (
        "429" in error_msg
        or "RATELIMIT_EXCEEDED" in error_msg
        or "quota" in error_msg.lower()
        or "rate limit" in error_msg.lower()
        or (hasattr(exception, "status_code") and exception.status_code == 429)
    )


@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=2, max=64),
    retry=retry_if_exception(is_rate_limit_error),
    reraise=True
)
def refine_text(original_text: str) -> str:
    """Refine text using AI - correct spelling, remove unnecessary words, maintain paragraph structure."""
    # the newest OpenAI model is "gpt-5" which was released August 7, 2025.
    # do not change this unless explicitly requested by the user
    response = openai_client.chat.completions.create(
        model="gpt-5",
        messages=[
            {
                "role": "system",
                "content": """당신은 이러닝 콘텐츠 스크립트 교정 전문가입니다. 다음 규칙에 따라 텍스트를 정제하세요:

1. 맞춤법과 문법 오류를 수정합니다
2. 불필요한 조사, 접속사, 반복 표현을 제거합니다
3. 문장을 간결하고 명확하게 다듬습니다
4. 원본 문단 구조(줄바꿈)를 그대로 유지합니다
5. 의미를 변경하지 않습니다

정제된 텍스트만 출력하세요. 설명이나 부연은 생략합니다."""
            },
            {
                "role": "user",
                "content": original_text
            }
        ],
        max_completion_tokens=8192
    )
    return response.choices[0].message.content or original_text


@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=2, max=64),
    retry=retry_if_exception(is_rate_limit_error),
    reraise=True
)
def split_scenes_by_topic(text: str) -> list[str]:
    """Split text into scenes based on topic/information using AI."""
    # the newest OpenAI model is "gpt-5" which was released August 7, 2025.
    # do not change this unless explicitly requested by the user
    response = openai_client.chat.completions.create(
        model="gpt-5",
        messages=[
            {
                "role": "system",
                "content": """당신은 이러닝 영상 콘텐츠 전문가입니다. 주어진 스크립트를 의미 단위(장면)로 분할하세요.

분할 기준:
1. 하나의 주제나 개념이 완결되는 단위로 분할
2. 각 장면은 약 30초~1분 분량의 나레이션이 되도록 조절
3. 자연스러운 흐름과 맥락을 유지
4. 너무 짧거나 너무 긴 장면은 피할 것

JSON 형식으로 응답하세요:
{"scenes": ["장면1 텍스트", "장면2 텍스트", ...]}"""
            },
            {
                "role": "user",
                "content": text
            }
        ],
        response_format={"type": "json_object"},
        max_completion_tokens=8192
    )
    
    result = json.loads(response.choices[0].message.content or '{"scenes": []}')
    return result.get("scenes", [text])


@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=2, max=64),
    retry=retry_if_exception(is_rate_limit_error),
    reraise=True
)
def split_scenes_by_sample(text: str, sample_text: str) -> list[str]:
    """Split text into scenes by learning from a sample storyboard."""
    # the newest OpenAI model is "gpt-5" which was released August 7, 2025.
    # do not change this unless explicitly requested by the user
    response = openai_client.chat.completions.create(
        model="gpt-5",
        messages=[
            {
                "role": "system",
                "content": """당신은 이러닝 영상 콘텐츠 전문가입니다. 
샘플 스토리보드의 장면 분할 패턴을 학습하여 새로운 스크립트를 동일한 방식으로 분할하세요.

샘플에서 다음을 분석하세요:
- 한 장면당 평균 문장 수
- 장면 전환 패턴
- 주제 분리 방식

분석된 패턴을 적용하여 새 스크립트를 분할하세요.

JSON 형식으로 응답하세요:
{"scenes": ["장면1 텍스트", "장면2 텍스트", ...]}"""
            },
            {
                "role": "user",
                "content": f"[샘플 스토리보드]\n{sample_text}\n\n[분할할 스크립트]\n{text}"
            }
        ],
        response_format={"type": "json_object"},
        max_completion_tokens=8192
    )
    
    result = json.loads(response.choices[0].message.content or '{"scenes": []}')
    return result.get("scenes", [text])


def split_scenes_by_rule(text: str, sentences_per_scene: int = 3) -> list[str]:
    """Split text into scenes by Korean sentence count rule (2-5 sentences per scene).
    
    Korean sentence ending criteria:
    - Ends with: . ? ! ." 다. 요. 죠.
    - Newlines are NOT sentence endings
    - Do not split on commas, conjunctions, or lecture-style connectors
    """
    text = text.replace('\n', ' ')
    text = re.sub(r'\s+', ' ', text).strip()
    
    sentence_pattern = re.compile(
        r'(?<=[.?!])"?\s+|'
        r'(?<=다\.)\s+|'
        r'(?<=요\.)\s+|'
        r'(?<=죠\.)\s+'
    )
    
    raw_sentences = sentence_pattern.split(text)
    raw_sentences = [s.strip() for s in raw_sentences if s.strip()]
    
    sentences = []
    i = 0
    while i < len(raw_sentences):
        current = raw_sentences[i]
        
        while i < len(raw_sentences) - 1:
            next_sent = raw_sentences[i + 1]
            
            ends_with_connector = re.search(
                r'(그리고|그래서|하지만|자,|그럼,|이제,|다음으로|'
                r'인데요,|거든요,|보시면,|같은 경우는)\s*$',
                current
            )
            
            starts_with_connector = re.match(
                r'^(그리고|그래서|하지만|자,|그럼,|이제,|다음으로)',
                next_sent
            )
            
            if ends_with_connector or starts_with_connector:
                current = current + ' ' + next_sent
                i += 1
            else:
                break
        
        sentences.append(current)
        i += 1
    
    if len(sentences) < 2:
        return [text]
    
    scene_lists = []
    current_scene = []
    
    for sentence in sentences:
        current_scene.append(sentence)
        if len(current_scene) >= sentences_per_scene:
            scene_lists.append(current_scene)
            current_scene = []
    
    if current_scene:
        if len(current_scene) >= 2:
            scene_lists.append(current_scene)
        elif scene_lists:
            last_scene_count = len(scene_lists[-1])
            if last_scene_count + len(current_scene) <= 5:
                scene_lists[-1].extend(current_scene)
            elif last_scene_count >= 3:
                borrowed = scene_lists[-1].pop()
                current_scene.insert(0, borrowed)
                scene_lists.append(current_scene)
            else:
                scene_lists[-1].extend(current_scene)
        else:
            scene_lists.append(current_scene)
    
    scenes = [' '.join(scene) for scene in scene_lists]
    
    return scenes if scenes else [text]
