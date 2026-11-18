FROM python:3.12-slim
WORKDIR /workspace
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch>=2.4'
RUN pip install --no-cache-dir 'huggingface_hub>=0.30,<2'
RUN python -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id='Oomni/mithi-v1-flash', revision='9dd0cb4fb4b4ab78849993e15a80488d05c34821', local_dir='/opt/mithi', allow_patterns=['config.json','decoder.safetensors','writer.safetensors','voices.safetensors','kokoro_config.json','requirements.txt','LICENSE','vocab.json','indic_encoder/**','mithi_tts/**'])"
RUN pip install --no-cache-dir -r /opt/mithi/requirements.txt
RUN python -m spacy download en_core_web_sm
COPY app/__init__.py app/audio.py ./app/
COPY lab ./lab/
ENV MITHI_MODEL_DIR=/opt/mithi PYTHONPATH=/opt/mithi HF_HUB_OFFLINE=1
ENV PORT=8080
CMD ["sh", "-c", "exec uvicorn lab.server:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1 --no-access-log --log-level warning --ws-max-size 150000"]
