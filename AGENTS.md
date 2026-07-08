# AGENTS.md

## Cursor Cloud specific instructions

### What this repo is (on this branch)
A minimal **Spring Boot 3.4.4 + Spring AI 1.0.0** web service (`springai-demo`).
It exposes one REST endpoint, `GET /ai/ask?message=...` (see
`src/main/java/com/example/springai/AiController.java`), which forwards the
message to an OpenAI chat model via Spring AI's `ChatClient` and returns
`{"message": ..., "reply": ...}` as JSON. Server runs on port `8080`.

> Note: `main` is an empty base branch; the application lives only on the
> feature branch(es). Build tooling below applies wherever `pom.xml` is present.

### Toolchain (already provisioned in the VM)
- **Java 21** (`/usr/lib/jvm/java-21-openjdk-amd64`) — the POM targets Java 17
  but builds/runs fine on 21. Export `JAVA_HOME` to the path above if a tool
  fails to locate the JDK.
- **Maven 3.8.7** (`mvn` on PATH). There is no Maven wrapper (`mvnw`) in the
  repo, so use the system `mvn`.
- There is **no separate linter/formatter** configured; `mvn compile` is the
  effective static check.

### Build / test / run (standard Maven; see README.md for the app-level summary)
- Build + unit tests: `mvn -B -ntp test`
- Package: `mvn -B -ntp package`
- Run (dev): `mvn -B -ntp spring-boot:run`

### Running / testing the AI endpoint (non-obvious)
- `spring.ai.openai.api-key` binds to the `OPENAI_API_KEY` env var
  (`src/main/resources/application.yml`). The app **starts without a key**, but
  a real call to `/ai/ask` will fail auth unless a valid key is set.
- The `contextLoads` test passes a dummy key via
  `@SpringBootTest(properties = "spring.ai.openai.api-key=test-key")`, so tests
  need no real key or network access.
- To exercise `/ai/ask` end-to-end **without** a real OpenAI key, point the
  client at a local mock and pass any non-empty key, e.g.:
  `OPENAI_API_KEY=demo mvn spring-boot:run -Dspring-boot.run.arguments="--spring.ai.openai.base-url=http://127.0.0.1:PORT"`
  where the mock implements `POST /v1/chat/completions` returning an OpenAI-style
  chat completion. Spring AI sends the request body with
  `Transfer-Encoding: chunked` (no `Content-Length`), so a mock must read
  chunked bodies.
- For a real reply, set `OPENAI_API_KEY` to a valid key and (optionally) change
  the model via `spring.ai.openai.chat.options.model` (default `gpt-4o-mini`).
