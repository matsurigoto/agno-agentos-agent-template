FROM agnohq/python:3.12

ARG USER=app
ARG APP_DIR=/app
ENV APP_DIR=${APP_DIR} \
    PYTHONPATH=${APP_DIR} \
    PYTHONUNBUFFERED=1 \
    HOME_REPO_DIR=/data/home-repo \
    WORKSPACE_ROOT=/data/workspaces \
    WIKI_MIRROR_DIR=/data/wiki-mirror

# git is required to clone the home repo / wiki repo / code repos.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd -g 61000 ${USER} \
    && useradd -g 61000 -u 61000 -ms /bin/bash -d ${APP_DIR} ${USER} \
    && mkdir -p /data && chown -R ${USER}:${USER} /data

WORKDIR ${APP_DIR}

COPY pyproject.toml ./
RUN uv pip install --system -r pyproject.toml

COPY --chown=${USER}:${USER} . .
RUN chmod +x scripts/entrypoint.sh

USER ${USER}
EXPOSE 8000

ENTRYPOINT ["/app/scripts/entrypoint.sh"]
CMD ["chill"]
