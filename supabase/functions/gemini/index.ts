// Pocket Agent's built-in Gemini. The API key stays here as a Supabase secret (GEMINI_API_KEY),
// never in the app or the repo, and only signed-in Pocket Agent users can call it.
// Deploy: supabase secrets set GEMINI_API_KEY=... && supabase functions deploy gemini --no-verify-jwt
// (--no-verify-jwt because this function checks the caller's session itself, below.)

const MODELS = new Set(["gemini-2.5-flash", "gemini-2.5-flash-lite"]);
const MAX_OUTPUT_TOKENS = 12000;
const MAX_BODY_BYTES = 200_000;

function reply(message: string, status: number): Response {
  return new Response(JSON.stringify({ error: message }), { status, headers: { "content-type": "application/json" } });
}

Deno.serve(async (request) => {
  if (request.method !== "POST") return reply("POST only.", 405);
  const key = Deno.env.get("GEMINI_API_KEY");
  if (!key) return reply("GEMINI_API_KEY is not set for this function.", 500);

  // A real, signed-in user of this project: Supabase Auth checks the access token.
  const user = await fetch(`${Deno.env.get("SUPABASE_URL")}/auth/v1/user`, {
    headers: {
      Authorization: request.headers.get("Authorization") ?? "",
      apikey: request.headers.get("apikey") ?? Deno.env.get("SUPABASE_ANON_KEY") ?? "",
    },
  });
  if (!user.ok) return reply("Sign in to Pocket Agent to use the built-in Gemini.", 401);

  const raw = await request.text();
  if (raw.length > MAX_BODY_BYTES) return reply("Request too large.", 413);
  let input: { model?: unknown; body?: Record<string, unknown> };
  try {
    input = JSON.parse(raw);
  } catch {
    return reply("Bad request.", 400);
  }
  const { model, body } = input ?? {};
  if (typeof model !== "string" || !MODELS.has(model) || typeof body !== "object" || body === null) {
    return reply("Bad request.", 400);
  }
  const config = (body.generationConfig ?? {}) as Record<string, unknown>;
  body.generationConfig = {
    ...config,
    maxOutputTokens: Math.min(Number(config.maxOutputTokens) || 2048, MAX_OUTPUT_TOKENS),
  };

  const answer = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-goog-api-key": key },
    body: JSON.stringify(body),
  });
  return new Response(answer.body, { status: answer.status, headers: { "content-type": "application/json" } });
});
