import { useStore } from '@nanostores/react'
import { useEffect, useState } from 'react'

import { PageLoader } from '@/components/page-loader'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import { replayPendingBrainEvents, subscribeBrainEvents } from '@/store/brain-events'
import { $starmapActivity, $starmapError, $starmapGraph, $starmapLoading, loadStarmapGraph } from '@/store/starmap'

import { LifeView } from './life'
import { BrainGraph } from '../brain-graph/brain-graph'
import { Panel, PanelEmpty } from '../overlays/panel'

// Memory overlay: the live, Obsidian-style force graph of everything PULSE has
// learned for a profile — every note is a node, every [[wikilink]] an edge.
// §14/§16: real-time Brain events drive graph updates; the 4s poll is removed.
export function StarmapView({ onClose }: { onClose: () => void }) {
  const { t } = useI18n()
  const [life, setLife] = useState(true)
  const graph = useStore($starmapGraph)
  const activities = useStore($starmapActivity)
  const loading = useStore($starmapLoading)
  const error = useStore($starmapError)

  useEffect(() => {
    void loadStarmapGraph(true)
  }, [])

  // §14: subscribe to real-time Brain events on mount; unsubscribe on unmount.
  useEffect(() => {
    const unsubscribe = subscribeBrainEvents()

    return unsubscribe
  }, [])

  useEffect(() => {
    if (graph) {
      replayPendingBrainEvents()
    }
  }, [graph])

  return (
    <Panel closeLabel={t.starmap.close} onClose={onClose}>
      <div className="mb-3 flex gap-2">
        <Button size="sm" variant={life ? 'default' : 'ghost'} onClick={() => setLife(true)}>
          Life
        </Button>
        <Button size="sm" variant={life ? 'ghost' : 'default'} onClick={() => setLife(false)}>
          StarMap
        </Button>
      </div>
      {life ? (
        <LifeView />
      ) : error ? (
        <PanelEmpty description={error} icon="warning" title={t.starmap.loadFailed} />
      ) : !graph && loading ? (
        <PageLoader aria-label={t.starmap.loading} className="min-h-0 flex-1" />
      ) : graph && graph.nodes.length === 0 ? (
        <PanelEmpty
          action={
            <Button onClick={() => void loadStarmapGraph(true)} size="sm" variant="outline">
              {t.starmap.refresh}
            </Button>
          }
          description={t.starmap.emptyDesc}
          icon="lightbulb"
          title={t.starmap.emptyTitle}
        />
      ) : graph ? (
        <BrainGraph activities={activities} graph={graph} onRefresh={() => void loadStarmapGraph(true)} />
      ) : null}
    </Panel>
  )
}
