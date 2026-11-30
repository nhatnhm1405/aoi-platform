const randomToken = () => crypto.randomUUID().split("-").join("")

export const randomEmail = () =>
  `test_${randomToken().slice(0, 12)}@example.com`

export const randomTeamName = () =>
  `Team ${Math.random().toString(36).substring(7)}`

// Always 16 characters: the API needs at least 8. `Math.random().toString(36)`
// is sometimes shorter.
export const randomPassword = () => randomToken().slice(0, 16)

export const slugify = (text: string) =>
  text
    .toLowerCase()
    .replace(/\s+/g, "-")
    .replace(/[^\w-]+/g, "")

export const randomItemTitle = () =>
  `Item ${Math.random().toString(36).substring(7)}`

export const randomItemDescription = () =>
  `Description ${Math.random().toString(36).substring(7)}`
