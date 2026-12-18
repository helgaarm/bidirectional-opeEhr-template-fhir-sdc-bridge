# Only use the allowlisted context staged by runtime.py.
FROM node@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8 AS node
FROM eclipse-temurin@sha256:a14f6874e06bff96fbb3eba067a30fdb3581cf6ec59e1666b0e32b8635242138
# Copy individual files to the root. Multi-file COPY changed directory timestamps on VFS.
COPY --from=node /usr/local/LICENSE /NODE-LICENSE
COPY --from=node /usr/local/bin/node /node
COPY --chown=10001:10001 app/ /demo/
WORKDIR /demo
USER 10001:10001
RUN printf '%s\n' \
      '33a44002e9325102d5c6b62ded489d780fa5de598991538bc3c83187718ce48f  /node' \
      '0d3371e921ea91519c5fb046f169eb2fb3ac3a9cee53d06a7e87604425dc491b  /NODE-LICENSE' \
      | sha256sum --check --strict - && sh compile.sh
ENTRYPOINT ["/node","--disable-warning=ExperimentalWarning","runtime.mjs"]
