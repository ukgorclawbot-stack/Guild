import { invoke } from '@tauri-apps/api/core';
import { emit } from '@tauri-apps/api/event';

export interface WindowOptions {
  label: string;
  title: string;
  url: string;
  width: number;
  height: number;
  x?: number;
  y?: number;
  resizable: boolean;
  decorations: boolean;
  transparent: boolean;
  always_on_top: boolean;
}

/**
 * WindowManager provides a clean interface for spawning and managing 
 * auxiliary windows (Sidebars, Overlays, etc.) from the React frontend.
 */
export const WindowManager = {
  /**
   * Spawns a new Tauri window with the specified options.
   * If the window already exists, it will be focused and its context updated.
   */
  async spawn(options: WindowOptions): Promise<void> {
    try {
      await invoke('spawn_window', { options });
      console.log(`[WindowManager] Spawned window: ${options.label}`);
    } catch (error) {
      if (typeof error === 'string' && (error.includes('already exists') || error.includes('LabelAlreadyExists'))) {
        await this.focus(options.label);
        
        // Extract context from URL if possible and emit update
        try {
          const url = new URL(options.url, window.location.origin);
          const appId = url.searchParams.get('app_id');
          const windowTitle = url.searchParams.get('window_title');
          
          if (appId || windowTitle) {
            await emit('aas://window-context-update', { 
              app_id: appId || 'Unknown', 
              window_title: windowTitle || 'Unknown focus' 
            });
          }
        } catch (e) {
          console.warn('[WindowManager] Failed to parse URL for context update:', e);
        }
      } else {
        console.error(`[WindowManager] Failed to spawn window ${options.label}:`, error);
        throw error;
      }
    }
  },

  /**
   * Closes a window by its unique label.
   */
  async dismiss(label: string): Promise<void> {
    try {
      await invoke('dismiss_window', { label });
      console.log(`[WindowManager] Dismissed window: ${label}`);
    } catch (error) {
      console.error(`[WindowManager] Failed to dismiss window ${label}:`, error);
    }
  },

  /**
   * Brings a window to the front and focuses it.
   */
  async focus(label: string): Promise<void> {
    try {
      await invoke('focus_window', { label });
    } catch (error) {
      console.error(`[WindowManager] Failed to focus window ${label}:`, error);
    }
  },

  /**
   * Repositions a window on the screen.
   */
  async setPosition(label: string, x: number, y: number): Promise<void> {
    try {
      await invoke('set_window_position', { label, x, y });
    } catch (error) {
      console.error(`[WindowManager] Failed to set position for ${label}:`, error);
    }
  }
};
