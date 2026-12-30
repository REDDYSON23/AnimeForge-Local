FROM python:3.11-slim
WORKDIR /studio
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg git curl espeak-ng && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
COPY requirements/ requirements/
RUN pip install --no-cache-dir -r requirements.txt
ARG INSTALL_DIFFUSION=0
ARG TORCH_INDEX=cu128
RUN if [ "$INSTALL_DIFFUSION" = "1" ]; then pip install --no-cache-dir torch torchvision --index-url "https://download.pytorch.org/whl/$TORCH_INDEX" && pip install --no-cache-dir -r requirements/diffusion.txt; fi
COPY . .
RUN mkdir -p /studio/models /studio/outputs /studio/projects
ENV DEPLOYMENT_MODE=cloud OFFLINE_MODE=true HOST=0.0.0.0 PORT=7860
EXPOSE 7860 7861
CMD ["python","app.py"]
