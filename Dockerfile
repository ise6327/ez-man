# Lambda image for the API. Build with --provenance=false: Lambda rejects images that carry
# buildx attestation manifests.
FROM public.ecr.aws/lambda/python:3.12 AS build
RUN pip install --no-cache-dir uv
WORKDIR /build
COPY pyproject.toml uv.lock ./
# Exact locked versions, minus packages the API never imports (the Lambda runtime replaces uvicorn).
RUN uv export --locked --no-dev --no-emit-project \
        --prune langchain --prune langchain-google-genai --prune uvicorn -o requirements.txt \
    && uv pip install --no-cache --python "$(command -v python3.12)" --target /deps -r requirements.txt

FROM public.ecr.aws/lambda/python:3.12
COPY --from=build /deps ${LAMBDA_TASK_ROOT}
COPY app ${LAMBDA_TASK_ROOT}/app
CMD ["app.main.handler"]
