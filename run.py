import logging

import uvicorn

# 配置日志格式
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

if __name__ == "__main__":
    # Ensure env vars are loaded or set defaults here if needed
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
