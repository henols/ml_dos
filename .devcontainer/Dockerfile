FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends \
      cc65 make python3 libarchive-zip-perl git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
