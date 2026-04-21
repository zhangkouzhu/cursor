# Spring Boot + Spring AI Demo

一个最小可运行示例：使用 Spring Boot 接入 Spring AI（OpenAI 模型）。

## 版本说明

- Maven `modelVersion`: `4.0.0`（这是 Maven POM 规范版本）
- Spring Boot: `3.4.4`
- Spring AI: `1.0.0`
- Java: `17+`（本环境用 Java 21 也可运行）

> 提示：Spring Framework 没有 “Spring 4 + Spring AI” 这个官方兼容组合。  
> Spring AI 需要较新的 Spring 生态（通常随 Spring Boot 3.x 使用）。

## 快速启动

1. 设置 OpenAI API Key：

```bash
export OPENAI_API_KEY=你的key
```

2. 启动项目（若本机已安装 Maven）：

```bash
mvn spring-boot:run
```

3. 调用测试接口：

```bash
curl "http://localhost:8080/ai/ask?message=你好，介绍下你自己"
```

返回示例：

```json
{
  "message": "你好，介绍下你自己",
  "reply": "..."
}
```
