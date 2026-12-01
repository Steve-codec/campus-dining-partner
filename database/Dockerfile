FROM mysql:8.0.46 AS test
COPY --chmod=0644 schema.sql /docker-entrypoint-initdb.d/01-schema.sql

FROM test AS dev
COPY --chmod=0644 seed.sql /docker-entrypoint-initdb.d/02-seed.sql
COPY --chmod=0644 app-grants.sql /docker-entrypoint-initdb.d/03-app-grants.sql
