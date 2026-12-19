# Only use the allowlisted context staged by runtime.py.
FROM node@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8 AS node
FROM eclipse-temurin@sha256:a14f6874e06bff96fbb3eba067a30fdb3581cf6ec59e1666b0e32b8635242138
WORKDIR /demo
# The archive keyring comes from the pinned Ubuntu base. Mounts never enter the image.
RUN --network=none --mount=type=bind,source=updates,target=/updates,ro \
    --mount=type=bind,from=node,source=/usr/local,target=/node-source,ro \
    --mount=type=tmpfs,target=/tmp \
    sh /updates/install.sh && \
    install -p -m 0644 /node-source/LICENSE /NODE-LICENSE && \
    install -p -m 0755 /node-source/bin/node /node && \
    chown 10001:10001 /demo
USER 10001:10001
RUN --network=none --mount=type=bind,source=app,target=/staged,ro \
    cp -R --preserve=mode,timestamps /staged/. /demo/ && \
    printf '%s\n' \
      '33a44002e9325102d5c6b62ded489d780fa5de598991538bc3c83187718ce48f  /node' \
      '0d3371e921ea91519c5fb046f169eb2fb3ac3a9cee53d06a7e87604425dc491b  /NODE-LICENSE' \
      | sha256sum --check --strict - && sh compile.sh
ENTRYPOINT ["/node","--disable-warning=ExperimentalWarning","runtime.mjs"]
