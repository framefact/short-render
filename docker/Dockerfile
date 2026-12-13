# Dependencies only, no code: the runner mounts the checkout at /w, so a code
# change never needs a new image, and a dependency change does.
#
#   docker build -f docker/Dockerfile -t short-pipeline:dev .
#   docker run --rm -v "$PWD:/w" -w /w short-pipeline:dev /opt/venv/bin/python run.py --config configs/example_sunset.json
#
# The image carries what setup.sh installs on a runner: ffmpeg, the Noto fonts,
# and the python venv (base + asr + images + denoise). It does not carry the
# optional WhisperX extras, which need a newer torch than DeepFilterNet allows;
# those still install at run time when a run asks for them.
FROM python:3.11-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VENV=/opt/venv \
    MPLBACKEND=Agg

RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg \
        fonts-noto-core fonts-noto-ui-core fonts-noto-color-emoji \
        fonts-dejavu-core \
        libgl1 libegl1 libfontconfig1 libglib2.0-0 libgomp1 \
        git curl ca-certificates xz-utils libxi6 libxxf86vm1 libxfixes3 \
        libxrender1 libxkbcommon0 libsm6 libice6 \
    && rm -rf /var/lib/apt/lists/*

# Blender, unpacked from the official build: the 3D beats render headless with
# it, so the image carries it instead of every runner downloading it
ARG BLENDER_VERSION=4.2.3
RUN curl -fsSL -o /tmp/blender.tar.xz \
        "https://download.blender.org/release/Blender4.2/blender-${BLENDER_VERSION}-linux-x64.tar.xz" \
    && mkdir -p /opt/blender \
    && tar -xJf /tmp/blender.tar.xz -C /opt/blender --strip-components=1 \
    && rm /tmp/blender.tar.xz \
    && ln -s /opt/blender/blender /usr/local/bin/blender \
    && blender --version | head -2

WORKDIR /opt/build
COPY requirements/ requirements/
COPY setup.sh ./
COPY pipeline/ pipeline/
COPY run.py ./

# same installer the runner uses, so the two paths cannot drift
# base + ASR + the image extras. The denoiser is left out on purpose: its
# torch 2.1.2 pin fights the newer torch the image extras pull in, so a run that
# asks for denoise installs it at run time instead of shipping a broken venv.
RUN chmod +x setup.sh \
    && ./setup.sh --with-images \
    && ln -s /opt/build/.venv /opt/venv \
    && rm -rf /root/.cache/pip /root/.cache/huggingface \
    && find /opt/build/.venv -name '__pycache__' -prune -exec rm -rf {} + \
    && du -sh /opt/venv/

ENV PATH=/opt/venv/bin:$PATH
WORKDIR /w

CMD ["/opt/venv/bin/python", "run.py", "--help"]
