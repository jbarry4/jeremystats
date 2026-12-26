# docker build -f hpc/Dockerfile -t leadline .
# docker run --rm -v /data:/data -v /path/to/leadline_models:/models leadline read /data/rec.lf.bin --out /data/res
FROM python:3.12-slim
COPY . /opt/leadline
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir "/opt/leadline[formats]"
ENV LEADLINE_MODELS=/models
ENTRYPOINT ["leadline"]
