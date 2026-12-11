ARG ANALYZER_IMAGE
FROM ${ANALYZER_IMAGE}
USER root
COPY *.yaml /policy/
RUN python -m spacy download fr_core_news_lg && python -c "import en_core_web_lg, fr_core_news_lg"
USER 1001
