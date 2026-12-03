import axios from 'axios'

// Adres API bierzemy z frontend/.env (VITE_API_URL, patrz .env.example).
// W `npm run dev` domyślnie lokalny backend, żeby lokalny frontend nigdy nie wysyłał
// testowych propozycji ani prób logowania na szkolny serwer. Fallback w buildzie
// produkcyjnym zostaje dla obecnego wdrożenia; ustaw VITE_API_URL przy buildzie.
const PRODUCTION_API = 'https://frog02-20689.wykr.es/api'
const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || (import.meta.env.DEV ? 'http://localhost:8000/api' : PRODUCTION_API),
})

const VOTER_KEY = 'voter_token'
const VOTER_PREV_KEY = 'voter_token_prev'

// Endpointy, które nie potrzebują sesji przeglądarki ucznia (nagłówka X-Voter-Token).
// Musi się zgadzać z backendem: endpointy z Depends(require_voter) w main.py NIE mogą tu
// trafić, a nowy endpoint DJ-a poza /api/admin trzeba tu dopisać, inaczej panel zakłada
// zbędne sesje ucznia.
const NO_VOTER = /^\/(admin|login|clear-playlist|board|session)/

const readStorage = (key) => {
  try {
    return localStorage.getItem(key)
  } catch {
    return null
  }
}

const writeStorage = (key, value) => {
  try {
    if (value === null) localStorage.removeItem(key)
    else localStorage.setItem(key, value)
  } catch {
    // tryb prywatny lub zablokowany storage: sesja będzie tylko w pamięci
  }
}

let memoryVoterToken = null
let pendingSession = null

export const ensureVoterToken = async () => {
  const existing = readStorage(VOTER_KEY) || memoryVoterToken
  if (existing) return existing
  if (!pendingSession) {
    pendingSession = api
      .post('/session')
      .then((res) => {
        memoryVoterToken = res.data.token
        writeStorage(VOTER_KEY, res.data.token)
        return res.data.token
      })
      .finally(() => {
        pendingSession = null
      })
  }
  return pendingSession
}

const resetVoterToken = () => {
  memoryVoterToken = null
  writeStorage(VOTER_KEY, null)
}

// Po zalogowaniu przez Górkę backend zwraca token konta, który zastępuje token przeglądarki.
// Poprzedni token odkładamy pod VOTER_PREV_KEY: na wspólnym komputerze w pokoju radia to
// token stanowiska (z wyższym limitem), więc wylogowanie ucznia musi go przywrócić, a nie
// zakładać nową anonimową sesję. Na prywatnym telefonie poprzedni token to zwykła sesja.
export const switchToAccount = (token) => {
  writeStorage(VOTER_PREV_KEY, readStorage(VOTER_KEY))
  memoryVoterToken = token
  writeStorage(VOTER_KEY, token)
}

export const leaveAccount = () => {
  const previous = readStorage(VOTER_PREV_KEY)
  writeStorage(VOTER_PREV_KEY, null)
  if (previous) {
    memoryVoterToken = previous
    writeStorage(VOTER_KEY, previous)
  } else {
    resetVoterToken()
  }
}

// Każde zapytanie: token DJ-a (localStorage 'token', ustawiany w AdminPanel.vue) idzie zawsze,
// jeśli jest, a backend sam ignoruje go poza /api/admin. Token ucznia dokładamy wszędzie poza
// NO_VOTER; ensureVoterToken() przy pierwszym zapytaniu zakłada sesję przez POST /session.
api.interceptors.request.use(async (config) => {
  const token = readStorage('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  if (!NO_VOTER.test(config.url || '')) {
    config.headers['X-Voter-Token'] = await ensureVoterToken()
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const config = error.config
    // Wygasła lub nieznana sesja ucznia: zakładamy nową i ponawiamy raz (_voterRetry chroni
    // przed pętlą). Dlatego błędne hasło Górki backend zwraca jako 400, a nie 401.
    if (error.response?.status === 401 && config && !config._voterRetry && !NO_VOTER.test(config.url || '')) {
      config._voterRetry = true
      resetVoterToken()
      return api(config)
    }
    return Promise.reject(error)
  },
)

export const errorMessage = (error, fallback) => error.response?.data?.detail || fallback

export default api
