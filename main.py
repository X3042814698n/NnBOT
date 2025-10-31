async def process_message_content(session, config, content):
    max_iterations = 5
    for i in range(max_iterations):
        old_content = content
        
        content = process_random_content(content)
        
        pattern = r'\[图片:(.*?)\]'
        matches = re.findall(pattern, content)
        
        if not matches:
            break
            
        for image_name in matches:
            clean_image_name = re.sub(r'[<>:"/\\|?*]', '', image_name)
            clean_image_name = clean_image_name.strip().lstrip(':').rstrip(':')
            
            cq_code = await send_image_message(session, config, None, clean_image_name)
            
            if cq_code:
                content = content.replace(f'[图片:{image_name}]', cq_code)
                print(f"[处理] 替换图片标记: {image_name} -> {cq_code[:50]}...")
            else:
                content = content.replace(f'[图片:{image_name}]', f'[图片加载失败: {image_name}]')
                print(f"[处理] 图片处理失败: {image_name}")
        
        if content == old_content:
            break
    
    return content
