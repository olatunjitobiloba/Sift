const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('siftDesktop', {
  pickFolder: () => ipcRenderer.invoke('sift:pick-folder'),
})
