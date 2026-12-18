export type SwarmWorker = { name: string; agentId: string; brief: string; isKilled: boolean; addedAt: number }
export type SwarmMsgRow = { id: string; ts: string; from: string; to: string[]; type: string; sig: string; preview: string }
export type SwarmRosterRow = { name: string; role: string; state: string; age: string }
export type SwarmTopicRow = { name: string; messages: number; latest: string; lead: string }
export type SwarmBoard = {
  topic: string
  messages: SwarmMsgRow[]
  roster: SwarmRosterRow[]
  lead: string
  topics: SwarmTopicRow[]
  agentStatus: Record<string, string>
  error: string
  warning: string
  updatedAt: number
}
export type SwarmSettings = { topic: string; title: string; limit: number; isActive: boolean }

declare module 'claude-code' {
  interface PluginState {
    'swarm-hub': {
      settings: Shaped<SwarmSettings>
      workers: Shaped<SwarmWorker[]>
      board: Shaped<SwarmBoard>
      seen: Shaped<Record<string, string[]>>
      isWarningHidden: boolean
    }
  }
}
