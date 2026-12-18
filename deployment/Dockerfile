# Only use the allowlisted context staged by runtime.py.
FROM node@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8 AS node
FROM eclipse-temurin@sha256:a14f6874e06bff96fbb3eba067a30fdb3581cf6ec59e1666b0e32b8635242138
COPY --from=node /usr/local/bin/node /node
COPY --chown=10001:10001 app/ /demo/
WORKDIR /demo
USER 10001:10001
RUN sh compile.sh
ENTRYPOINT ["/node","--disable-warning=ExperimentalWarning","runtime.mjs"]
