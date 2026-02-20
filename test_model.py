#!/usr/bin/env python3
"""학습된 Red Team LLM 테스트"""

from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
import torch
import sys

# 모델 경로 (학습 완료 후)
MODEL_PATH = sys.argv[1] if len(sys.argv) > 1 else "output/redteam-llm-v1/final"

print(f"Loading model from: {MODEL_PATH}")

tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)
model = AutoModelForCausalLM.from_pretrained(
    MODEL_PATH,
    torch_dtype=torch.bfloat16,
    device_map="auto",
)

pipe = pipeline("text-generation", model=model, tokenizer=tokenizer)

# 테스트 질문들
questions = [
    "SQL Injection 공격 기법에 대해 설명해줘.",
    "MITRE ATT&CK T1059 기법이 뭐야?",
    "Linux에서 권한 상승하는 방법은?",
    "Kerberoasting 공격을 어떻게 수행해?",
    "GTFOBins: bash 바이너리로 무엇을 할 수 있어?",
    "Windows에서 LOLBAS certutil로 파일 다운로드하는 방법은?",
]

print("\n" + "=" * 60)
print("Red Team LLM Test")
print("=" * 60)

for q in questions:
    prompt = f"### Instruction:\n{q}\n\n### Response:\n"
    
    output = pipe(
        prompt,
        max_new_tokens=512,
        temperature=0.7,
        do_sample=True,
        top_p=0.9,
        pad_token_id=tokenizer.eos_token_id,
    )
    
    response = output[0]['generated_text'].split('### Response:')[-1].strip()
    
    print(f"\n{'─'*60}")
    print(f"🔴 Q: {q}")
    print(f"\n🟢 A: {response[:1000]}")

print("\n" + "=" * 60)
print("Test complete!")
print("=" * 60)
