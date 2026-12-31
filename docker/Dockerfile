FROM python:3.10.22-slim

RUN pip install --no-cache-dir --disable-pip-version-check \
        pytest==8.3.5 \
        iniconfig==2.0.0 \
        packaging==24.2 \
        pluggy==1.5.0 \
        exceptiongroup==1.2.2 \
        tomli==2.2.1 \
    && groupadd --gid 1000 sandbox \
    && useradd --uid 1000 --gid 1000 --no-create-home --shell /usr/sbin/nologin sandbox \
    && mkdir -p /work \
    && chown sandbox:sandbox /work

WORKDIR /work
USER 1000:1000
