import { type APIRequestContext, expect } from "@playwright/test"

import { createUser } from "./api"
import { randomEmail, randomPassword } from "./random"

const api = `${process.env.VITE_API_URL ?? "http://localhost:8000"}/api/v1`

export async function createInterviewSession(
  request: APIRequestContext,
  questionCount = 1,
) {
  const email = randomEmail(),
    password = randomPassword()
  await createUser({ email, password, role: "hr" })
  const login = await request.post(`${api}/auth/login`, {
    form: { username: email, password },
  })
  const headers = {
    Authorization: `Bearer ${(await login.json()).access_token}`,
  }
  const position = await request.post(`${api}/job-positions/`, {
    headers,
    data: { title: `Voice ${crypto.randomUUID()}` },
  })
  const candidate = await request.post(`${api}/candidates/`, {
    headers,
    data: {
      full_name: "Interview Candidate",
      email: randomEmail(),
      job_position_id: (await position.json()).id,
    },
  })
  const questionIds: string[] = []
  for (let i = 0; i < questionCount; i++) {
    const question = await request.post(`${api}/questions/`, {
      headers,
      data: {
        content: `Describe a successful project, example ${i + 1}.`,
        skill: "Communication",
        difficulty: "medium",
      },
    })
    expect(question.status()).toBe(201)
    questionIds.push((await question.json()).id)
  }
  const session = await request.post(`${api}/sessions/`, {
    headers,
    data: {
      candidate_id: (await candidate.json()).id,
      question_count: questionCount,
      duration_minutes: 10,
    },
  })
  const url = `${api}/sessions/${(await session.json()).id}`
  for (const [path, data] of [
    ["questions", { question_ids: questionIds }],
    ["criteria", { items: [{ name: "Communication", weight_percent: 100 }] }],
  ] as const) {
    expect(
      (await request.put(`${url}/${path}`, { headers, data })).ok(),
    ).toBeTruthy()
  }
  const opened = await request.post(`${url}/open`, { headers })
  expect(opened.ok()).toBeTruthy()
  return {
    path: new URL((await opened.json()).join_url).pathname,
    sessionUrl: url,
    headers,
  }
}
