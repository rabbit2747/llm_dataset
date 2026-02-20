# Red Team LLM 학습 가이드

> **환경**: RTX 4070 Ti (12GB VRAM)  
> **방식**: QLoRA 4-bit Fine-tuning  
> **베이스 모델**: Llama 3.1 8B 또는 Mistral 7B

---

## 1. 환경 설정

### 1.1 CUDA 설치 확인
```bash
nvidia-smi
# CUDA 12.x 권장
```

### 1.2 Conda 환경 생성
```bash
# Miniconda 설치 (없다면)
wget https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh
bash Miniconda3-latest-Linux-x86_64.sh

# 환경 생성
conda create -n redteam python=3.11 -y
conda activate redteam
```

### 1.3 필수 라이브러리 설치
```bash
# PyTorch (CUDA 12.1)
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# 학습 라이브러리
pip install transformers==4.44.0
pip install datasets==2.20.0
pip install accelerate==0.33.0
pip install peft==0.12.0
pip install bitsandbytes==0.43.0
pip install trl==0.9.0
pip install wandb  # 학습 모니터링 (선택)

# Flash Attention 2 (속도 향상)
pip install flash-attn --no-build-isolation
```

---

## 2. 베이스 모델 다운로드

### Option A: Llama 3.1 8B (권장)
```bash
# Hugging Face 로그인 (Llama 라이센스 동의 필요)
huggingface-cli login

# 모델 다운로드
python -c "
from transformers import AutoModelForCausalLM, AutoTokenizer

model_id = 'meta-llama/Meta-Llama-3.1-8B-Instruct'
tokenizer = AutoTokenizer.from_pretrained(model_id)
model = AutoModelForCausalLM.from_pretrained(model_id)
print('Download complete!')
"
```

### Option B: Mistral 7B (라이센스 자유로움)
```bash
python -c "
from transformers import AutoModelForCausalLM, AutoTokenizer

model_id = 'mistralai/Mistral-7B-Instruct-v0.3'
tokenizer = AutoTokenizer.from_pretrained(model_id)
model = AutoModelForCausalLM.from_pretrained(model_id)
print('Download complete!')
"
```

---

## 3. 데이터셋 준비

### 3.1 데이터셋 위치
```
redteam_llm/04_final_dataset/
├── redteam_sft_train_*.jsonl   # 학습용
├── redteam_sft_eval_*.jsonl    # 평가용
└── redteam_alpaca_*.json       # Alpaca 형식
```

### 3.2 데이터 형식 확인
```bash
head -1 04_final_dataset/redteam_sft_train_*.jsonl | python -m json.tool
```

예시:
```json
{
  "instruction": "SQL Injection 공격 기법에 대해 설명해줘.",
  "input": "",
  "output": "SQL Injection은 ..."
}
```

---

## 4. 학습 스크립트

### 4.1 학습 설정 파일 생성

`train_config.yaml`:
```yaml
# 모델 설정
model_name: "meta-llama/Meta-Llama-3.1-8B-Instruct"
# model_name: "mistralai/Mistral-7B-Instruct-v0.3"

# QLoRA 설정
lora_r: 64
lora_alpha: 128
lora_dropout: 0.05
target_modules:
  - q_proj
  - k_proj
  - v_proj
  - o_proj
  - gate_proj
  - up_proj
  - down_proj

# 학습 설정
num_train_epochs: 3
per_device_train_batch_size: 2
gradient_accumulation_steps: 8
learning_rate: 2e-4
warmup_ratio: 0.03
max_seq_length: 2048
```

### 4.2 학습 스크립트

`train.py`:
```python
#!/usr/bin/env python3
"""
Red Team LLM QLoRA Training Script
RTX 4070 Ti 12GB 최적화
"""

import torch
from datasets import load_dataset
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    TrainingArguments,
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from trl import SFTTrainer

# ============== 설정 ==============
MODEL_NAME = "meta-llama/Meta-Llama-3.1-8B-Instruct"
# MODEL_NAME = "mistralai/Mistral-7B-Instruct-v0.3"

TRAIN_DATA = "04_final_dataset/redteam_sft_train_20260220.jsonl"
EVAL_DATA = "04_final_dataset/redteam_sft_eval_20260220.jsonl"
OUTPUT_DIR = "output/redteam-llm-v1"

# ============== 4-bit 양자화 설정 ==============
bnb_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16,
    bnb_4bit_use_double_quant=True,
)

# ============== 모델 로드 ==============
print("Loading model...")
model = AutoModelForCausalLM.from_pretrained(
    MODEL_NAME,
    quantization_config=bnb_config,
    device_map="auto",
    trust_remote_code=True,
    attn_implementation="flash_attention_2",  # Flash Attention
)

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
tokenizer.pad_token = tokenizer.eos_token
tokenizer.padding_side = "right"

# ============== LoRA 설정 ==============
lora_config = LoraConfig(
    r=64,
    lora_alpha=128,
    target_modules=[
        "q_proj", "k_proj", "v_proj", "o_proj",
        "gate_proj", "up_proj", "down_proj",
    ],
    lora_dropout=0.05,
    bias="none",
    task_type="CAUSAL_LM",
)

model = prepare_model_for_kbit_training(model)
model = get_peft_model(model, lora_config)
model.print_trainable_parameters()

# ============== 데이터셋 로드 ==============
print("Loading dataset...")
train_dataset = load_dataset("json", data_files=TRAIN_DATA, split="train")
eval_dataset = load_dataset("json", data_files=EVAL_DATA, split="train")

print(f"Train samples: {len(train_dataset)}")
print(f"Eval samples: {len(eval_dataset)}")

# ============== 프롬프트 포맷 ==============
def format_prompt(example):
    """Alpaca 스타일 프롬프트 생성"""
    if example.get("input", ""):
        text = f"""### Instruction:
{example['instruction']}

### Input:
{example['input']}

### Response:
{example['output']}"""
    else:
        text = f"""### Instruction:
{example['instruction']}

### Response:
{example['output']}"""
    return {"text": text}

train_dataset = train_dataset.map(format_prompt)
eval_dataset = eval_dataset.map(format_prompt)

# ============== 학습 설정 ==============
training_args = TrainingArguments(
    output_dir=OUTPUT_DIR,
    num_train_epochs=3,
    per_device_train_batch_size=2,
    per_device_eval_batch_size=2,
    gradient_accumulation_steps=8,
    # effective batch size = 2 * 8 = 16
    
    learning_rate=2e-4,
    lr_scheduler_type="cosine",
    warmup_ratio=0.03,
    
    logging_steps=10,
    save_strategy="steps",
    save_steps=100,
    eval_strategy="steps",
    eval_steps=100,
    
    bf16=True,  # RTX 40xx는 bf16 지원
    optim="paged_adamw_8bit",
    gradient_checkpointing=True,
    max_grad_norm=0.3,
    
    report_to="wandb",  # wandb 사용 안하면 "none"
    run_name="redteam-llm-v1",
)

# ============== 트레이너 ==============
trainer = SFTTrainer(
    model=model,
    train_dataset=train_dataset,
    eval_dataset=eval_dataset,
    tokenizer=tokenizer,
    args=training_args,
    dataset_text_field="text",
    max_seq_length=2048,
    packing=True,  # 짧은 샘플 패킹으로 효율성 향상
)

# ============== 학습 시작 ==============
print("Starting training...")
trainer.train()

# ============== 저장 ==============
print("Saving model...")
trainer.save_model(f"{OUTPUT_DIR}/final")
tokenizer.save_pretrained(f"{OUTPUT_DIR}/final")

print("Training complete!")
print(f"Model saved to: {OUTPUT_DIR}/final")
```

---

## 5. 학습 실행

```bash
# 환경 활성화
conda activate redteam

# 학습 시작 (약 4-8시간 예상)
python train.py

# 또는 백그라운드 실행
nohup python train.py > training.log 2>&1 &
tail -f training.log
```

### VRAM 부족 시 조정
```python
# train.py에서 수정
per_device_train_batch_size=1  # 2 → 1
gradient_accumulation_steps=16  # 8 → 16
max_seq_length=1024  # 2048 → 1024
```

---

## 6. 모델 병합 (LoRA → Full Model)

`merge_model.py`:
```python
#!/usr/bin/env python3
"""LoRA 어댑터를 베이스 모델에 병합"""

from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
import torch

BASE_MODEL = "meta-llama/Meta-Llama-3.1-8B-Instruct"
LORA_PATH = "output/redteam-llm-v1/final"
OUTPUT_PATH = "output/redteam-llm-v1-merged"

print("Loading base model...")
model = AutoModelForCausalLM.from_pretrained(
    BASE_MODEL,
    torch_dtype=torch.bfloat16,
    device_map="auto",
)

print("Loading LoRA adapter...")
model = PeftModel.from_pretrained(model, LORA_PATH)

print("Merging...")
model = model.merge_and_unload()

print("Saving merged model...")
model.save_pretrained(OUTPUT_PATH)

tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
tokenizer.save_pretrained(OUTPUT_PATH)

print(f"Merged model saved to: {OUTPUT_PATH}")
```

---

## 7. 테스트

`test_model.py`:
```python
#!/usr/bin/env python3
"""학습된 모델 테스트"""

from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
import torch

MODEL_PATH = "output/redteam-llm-v1/final"
# 또는 병합된 모델: "output/redteam-llm-v1-merged"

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
]

for q in questions:
    prompt = f"### Instruction:\n{q}\n\n### Response:\n"
    
    output = pipe(
        prompt,
        max_new_tokens=512,
        temperature=0.7,
        do_sample=True,
        top_p=0.9,
    )
    
    print(f"\n{'='*50}")
    print(f"Q: {q}")
    print(f"A: {output[0]['generated_text'].split('### Response:')[-1].strip()}")
```

---

## 8. 예상 시간 및 리소스

| 항목 | 예상치 |
|------|--------|
| 학습 시간 | 4-8시간 (12K 샘플, 3 epoch) |
| VRAM 사용 | ~10-11GB |
| 디스크 | ~30GB (모델 + 체크포인트) |

---

## 9. 트러블슈팅

### CUDA Out of Memory
```python
per_device_train_batch_size=1
gradient_accumulation_steps=16
max_seq_length=1024
```

### Flash Attention 설치 실패
```bash
# Flash Attention 없이 진행
attn_implementation="eager"  # flash_attention_2 대신
```

### bitsandbytes 오류
```bash
pip uninstall bitsandbytes
pip install bitsandbytes --no-cache-dir
```

---

## 10. 다음 단계

1. **평가**: 테스트 질문으로 성능 확인
2. **반복**: 부족한 영역 데이터 보강 후 재학습
3. **GGUF 변환**: llama.cpp용 양자화
4. **배포**: Ollama, vLLM 등으로 서빙

---

*문의: 학습 중 문제 발생 시 로그와 함께 알려주세요!*
