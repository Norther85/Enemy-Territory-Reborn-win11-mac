# The control panel. Python's own library is all it needs.
FROM python:3.13-alpine
RUN adduser -D -u 1000 et
COPY app.py settings.json /panel/
COPY static /panel/static
USER et
EXPOSE 8000
CMD ["python", "-u", "/panel/app.py"]
