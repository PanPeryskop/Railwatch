export type Station = {
  external_id: string
  name: string
}

export type Train = {
  category: string
  number: string
}

export type Connection = {
  travel_date: string
  departure: string
  arrival: string
  duration_min: number
  transfers: number
  trains: Train[]
  price: string | null
}

export type Filters = {
  depart_after: string
  depart_before: string
  max_transfers: number | null
  brands: string[]
}

export type Query = {
  origin: Station
  destination: Station
  travel_date: string
  filters: Filters
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, init)
  if (!response.ok) {
    throw new Error(`Błąd serwera (${response.status})`)
  }
  return response.json()
}

export function findStations(query: string) {
  return request<Station[]>(`/stations?q=${encodeURIComponent(query)}`)
}

export function searchConnections(query: Query) {
  return request<Connection[]>("/search", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(query),
  })
}
