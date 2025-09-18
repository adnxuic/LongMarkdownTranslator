import os
import requests
from urllib.parse import urlparse

def download_image():
    # 图片URL
    image_url = "https://cdn-mineru.openxlab.org.cn/result/2025-09-08/dd415bb9-4c6a-4b04-bb93-3b8b48189efb/e4dfec0f48ca9dcf60ac0db0cd78a3af87bd677c6ea82d1ef19016fb1e742662.jpg"
    
    # 目标文件夹
    download_folder = "test/picturedown"
    
    # 确保目录存在
    if not os.path.exists(download_folder):
        os.makedirs(download_folder)
        print(f"创建目录: {download_folder}")
    
    try:
        # 发送GET请求下载图片
        response = requests.get(image_url, stream=True)
        response.raise_for_status()  # 检查HTTP错误
        
        # 从URL解析文件名
        parsed_url = urlparse(image_url)
        filename = os.path.basename(parsed_url.path)
        
        # 完整文件路径
        file_path = os.path.join(download_folder, filename)
        
        # 保存图片
        with open(file_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        print(f"图片下载成功: {file_path}")
        return file_path
        
    except requests.exceptions.RequestException as e:
        print(f"下载失败: {e}")
        return None
    except Exception as e:
        print(f"保存文件时出错: {e}")
        return None

if __name__ == "__main__":
    download_image()
