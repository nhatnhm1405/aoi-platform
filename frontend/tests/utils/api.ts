// Test accounts are created the way an Admin does it: `POST /users`.
import { AuthService, type UserCreate, UsersService } from "../../src/client"
import { client } from "../../src/client/client.gen"
import { firstSuperuser, firstSuperuserPassword } from "../config.ts"

client.setConfig({
  baseURL: `${process.env.VITE_API_URL}`,
})

let adminToken: Promise<string> | undefined

const getAdminToken = () => {
  adminToken ??= AuthService.login({
    body: { username: firstSuperuser, password: firstSuperuserPassword },
  }).then((response) => response.data.access_token)
  return adminToken
}

export const createUser = async ({
  email,
  password,
  fullName = "Test User",
  role = "hr",
}: {
  email: string
  password: string
  fullName?: string
  role?: UserCreate["role"]
}) => {
  const response = await UsersService.createUser({
    body: { email, password, full_name: fullName, role },
    headers: { Authorization: `Bearer ${await getAdminToken()}` },
  })
  return response.data
}
