package main

import (
	"fmt"
	"image/color"
	"image"
	"image/png"
	"log"
	"os"
	"path/filepath"
	"strings"
	"unicode"

	"github.com/mogaika/god_of_war_browser/pack"
	file_wad "github.com/mogaika/god_of_war_browser/pack/wad"
	file_gfx "github.com/mogaika/god_of_war_browser/pack/wad/gfx"
	file_txr "github.com/mogaika/god_of_war_browser/pack/wad/txr"
	"github.com/mogaika/god_of_war_browser/vfs"
)

func contentKey(p []byte) uint64 {
	n := len(p)
	h := uint64(n) * 0x9E3779B97F4A7C15
	mix := func(v uint64) {
		h ^= v + 0x9E3779B97F4A7C15 + (h << 6) + (h >> 2)
		h *= 0xBF58476D1CE4E5B9
	}
	step := n/64 &^ 7
	if step < 8 {
		step = 8
	}
	for i := 0; i+8 <= n; i += step {
		mix(uint64(p[i]) | uint64(p[i+1])<<8 | uint64(p[i+2])<<16 | uint64(p[i+3])<<24 |
			uint64(p[i+4])<<32 | uint64(p[i+5])<<40 | uint64(p[i+6])<<48 | uint64(p[i+7])<<56)
	}
	var v uint64
	m := n
	if m > 8 {
		m = 8
	}
	for j := 0; j < m; j++ {
		v |= uint64(p[n-m+j]) << (8 * j)
	}
	mix(v)
	return h
}

func mix64(a, b uint64) uint64 {
	z := a ^ (b + 0x9E3779B97F4A7C15 + (a<<6) + (a>>2))
	z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9
	z = (z ^ (z >> 27)) * 0x94D049BB133111EB
	return z ^ (z >> 31)
}

func fnv(e []uint32, mask uint32) uint64 {
	h := uint64(0xcbf29ce484222325)
	for _, x := range e {
		h ^= uint64(x & mask)
		h *= 0x100000001b3
	}
	return h
}

func texDump(rootfs vfs.Directory, outDir string) {
	names, err := rootfs.List()
	if err != nil {
		log.Printf("Failed to list rootfs: %v", err)
		return
	}

	var count int

	for _, fname := range names {
		if !strings.HasSuffix(strings.ToLower(fname), ".wad") {
			continue
		}

		data, err := pack.GetInstanceHandler(rootfs, fname)
		if err != nil {
			log.Printf("Failed to get instance handler for %s: %v", fname, err)
			continue
		}

		wad, ok := data.(*file_wad.Wad)
		if !ok {
			continue
		}

		for _, node := range wad.Nodes {
			func() {
				defer func() {
					if r := recover(); r != nil {
						log.Printf("Panic processing node %s in %s: %v", node.Tag.Name, fname, r)
					}
				}()

				inst, _, err := wad.GetInstanceFromNode(node.Id)
				if err != nil {
					return
				}

				tx, ok := inst.(*file_txr.Texture)
				if !ok || tx.GfxName == "" || tx.PalName == "" {
					return
				}

				gfxNode := wad.GetNodeByName(tx.GfxName, node.Id, false)
				palNode := wad.GetNodeByName(tx.PalName, node.Id, false)
				if gfxNode == nil || palNode == nil {
					return
				}

				gfxInst, _, err := wad.GetInstanceFromNode(gfxNode.Id)
				if err != nil {
					return
				}
				palInst, _, err := wad.GetInstanceFromNode(palNode.Id)
				if err != nil {
					return
				}

				gfx, ok := gfxInst.(*file_gfx.GFX)
				if !ok {
					return
				}
				pal, ok := palInst.(*file_gfx.GFX)
				if !ok {
					return
				}

				psm := gfx.GetPSM()
				if psm != file_gfx.GS_PSM_PSMT8 && psm != file_gfx.GS_PSM_PSMT8H && psm != file_gfx.GS_PSM_PSMT4 {
					return
				}

				for gi := range gfx.Data {
					for pi := range pal.Data {
						idx := gfx.AsPaletteIndexes(gi)
						w, h := gfx.Width, gfx.RealHeight
						var base []byte
						if psm == file_gfx.GS_PSM_PSMT4 {
							base = make([]byte, len(idx)/2)
							for k := range base {
								base[k] = idx[2*k]&15 | (idx[2*k+1]&15)<<4
							}
						} else {
							base = idx
						}

						palData, err := pal.AsRawPalette(pi)
						if err != nil || len(palData) < 16 {
							continue
						}

						var count int
						if psm == file_gfx.GS_PSM_PSMT4 {
							count = 16
						} else {
							count = 256
						}
						if len(palData) < count {
							continue
						}

						mask := uint32(0xFFFFFFFF)
						key := mix64(contentKey(base), fnv(palData[:count], mask))
						if key == 0 || key == 1 {
							key = contentKey(base)
						}

						img := image.NewNRGBA(image.Rect(0, 0, int(w), int(h)))
						for y := 0; y < int(h); y++ {
							for x := 0; x < int(w); x++ {
								var idxVal byte
								if psm == file_gfx.GS_PSM_PSMT4 {
									idxVal = idx[y*int(w)+x] & 15
								} else {
									idxVal = idx[y*int(w)+x]
								}
								c := palData[idxVal]
								r, g, b, a := c&255, (c>>8)&255, (c>>16)&255, (c>>24)&255
								alpha := uint8(a)
								if alpha < 128 {
									alpha <<= 1
								} else {
									alpha = 255
								}
								img.Set(x, y, color.NRGBA{uint8(r), uint8(g), uint8(b), alpha})
							}
						}

						filename := filepath.Join(outDir, strings.Map(func(r rune) rune {
							if unicode.IsLetter(r) || unicode.IsDigit(r) || r == '.' {
								return r
							}
							return '_'
						}, fmt.Sprintf("%016x.png", key)))

						_, err = os.Stat(filename)
						if err == nil {
							continue
						}

						f, err := os.Create(filename)
						if err != nil {
							log.Printf("Failed to create file %s: %v", filename, err)
							continue
						}
						err = png.Encode(f, img)
						f.Close()
						if err != nil {
							log.Printf("Failed to encode PNG for %s: %v", filename, err)
							continue
						}

						count++

						// Write to textures_index.tsv
						indexFile, err := os.OpenFile(filepath.Join(outDir, "textures_index.tsv"), os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0644)
						if err == nil {
							fmt.Fprintf(indexFile, "%016x\t%d\t%d\t0\t0\t%016x.png\n", key, w, h, key)
							indexFile.Close()
						}

						// Write to origin.tsv
						originFile, err := os.OpenFile(filepath.Join(outDir, "origem.tsv"), os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0644)
						if err == nil {
							fmt.Fprintf(originFile, "%016x\t%d\t%d\t0\t0\t%016x.png\t%s\t%s\n", key, w, h, key, fname, node.Tag.Name)
							originFile.Close()
						}
					}
				}
			}()
		}
	}

	log.Printf("Exported %d textures", count)
}
