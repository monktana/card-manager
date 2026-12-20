// Strich-Icons wie in der App (`Bogen.kt`): 24er-Raster, 2 Strich, runde Enden, keine Füllung.

const icon = (path: string) => () => (
  <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d={path} /></svg>
)

export const StackIcon = icon('M8 6H18V20H8Z M5 17V3H14')
export const DeckBoxIcon = icon('M4 11H20V20H4Z M7 11V4H14V11 M11 7L17 6L17.5 11')
export const SwapIcon = icon('M4 8H18 M14 4L18 8L14 12 M20 16H6 M10 12L6 16L10 20')
export const FilterIcon = icon('M4 7H20 M7 12H17 M10 17H14')
export const ShelfIcon = icon('M4 4H20V20H4Z M4 12H20 M10 8H14 M10 16H14')
export const LogIcon = icon('M5 4H19V20H5Z M9 9H15 M9 13H15 M9 17H12')
export const RefreshIcon = icon('M19 8A8 8 0 1 0 20 13 M20 4V8.5H15.5')
export const CloseIcon = icon('M6 6L18 18 M18 6L6 18')
export const DownIcon = icon('M6 9L12 15L18 9')
export const UpIcon = icon('M6 15L12 9L18 15')
export const DownloadIcon = icon('M12 4V15 M7.5 11L12 15.5L16.5 11 M5 20H19')
export const PlusIcon = icon('M12 5V19 M5 12H19')
export const PencilIcon = icon('M4 20L5 15.5L16 4.5L19.5 8L8.5 19Z M13.5 7L17 10.5')
export const CheckIcon = icon('M5 12.5L10 17L19 7')
