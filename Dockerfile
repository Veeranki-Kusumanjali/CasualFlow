FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN mkdir -p /app/data && chown -R 10001:10001 /app
USER 10001:10001
ENV PYTHONUNBUFFERED=1 PORT=8001 CASUALFLOW_WORKSPACES=/app/data/workspaces
EXPOSE 8001
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.getenv('PORT','8001')+'/api/health',timeout=3).read()"
CMD ["python","app.py","--host","0.0.0.0","--public-demo","--public-accounts"]
