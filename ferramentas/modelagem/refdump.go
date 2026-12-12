package main

import (
	"bufio"
	"encoding/binary"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"strings"
	"github.com/mogaika/god_of_war_browser/pack"
	file_wad "github.com/mogaika/god_of_war_browser/pack/wad"
	file_mesh "github.com/mogaika/god_of_war_browser/pack/wad/mesh"
	"github.com/mogaika/god_of_war_browser/vfs"
)

func refDump(rootfs vfs.Directory, outFile string) {
	file, err := os.Create(outFile)
	if err != nil {
		log.Fatalf("Failed to create output file: %v", err)
	}
	defer file.Close()

	writer := bufio.NewWriter(file)
	defer writer.Flush()

	_, err = writer.WriteString("# wadName\tnode.Tag.Name\tpi\tgi\toi\tc\ti\tqwc\tstart\thash\n")
	if err != nil {
		log.Fatalf("Failed to write header: %v", err)
	}

	names, err := rootfs.List()
	if err != nil {
		log.Fatalf("Failed to list files: %v", err)
	}

	lineCount := 0

	for _, fname := range names {
		if strings.ToUpper(filepath.Ext(fname)) != ".WAD" {
			continue
		}

		data, err := pack.GetInstanceHandler(rootfs, fname)
		if err != nil {
			log.Printf("Failed to get instance handler for %s: %v", fname, err)
			continue
		}

		w, ok := data.(*file_wad.Wad)
		if !ok {
			continue
		}

		wadName := strings.TrimSuffix(fname, filepath.Ext(fname))

		for _, node := range w.Nodes {
			inst, _, err := w.GetInstanceFromNode(node.Id)
			if err != nil {
				log.Printf("Failed to get instance from node %s: %v", node.Id, err)
				continue
			}

			m, ok := inst.(*file_mesh.Mesh)
			if !ok {
				continue
			}

			raw := node.Tag.Data
			for pi, part := range m.Parts {
				for gi, group := range part.Groups {
					for oi, o := range group.Objects {
						dmaCalls := o.InstancesCount * uint32(o.TextureLayersCount)
						for c := uint32(0); c < dmaCalls; c++ {
							packetOffset := o.Offset + 0x20 + c*o.DmaTagsCountPerPacket*0x10
							for i := uint32(0); i < o.DmaTagsCountPerPacket; i++ {
								pos := packetOffset + i*0x10
								tag := binary.LittleEndian.Uint64(raw[pos:])
								id := (tag >> 28) & 7
								qwc := uint32(tag & 0xffff)
								addr := uint32((tag >> 32) & 0x7fffffff)
								if id != 3 || qwc == 0 {
									continue
								}
								start := addr + o.Offset
								end := start + qwc*16
								if end > uint32(len(raw)) {
									continue
								}
								h := fnv64words(raw[start:end])
								// REFDUMP_BLOCOS=<nome do nó>: grava também os bytes de cada bloco desse nó em <saída>.blocos/<hash>.bin
								if want := os.Getenv("REFDUMP_BLOCOS"); want != "" && want == node.Tag.Name {
									dir := outFile + ".blocos"
									os.MkdirAll(dir, 0755)
									os.WriteFile(filepath.Join(dir, fmt.Sprintf("%016x.bin", h)), raw[start:end], 0644)
								}
								_, err := writer.WriteString(fmt.Sprintf("%s\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%016x\t%016x\n", wadName, node.Tag.Name, pi, gi, oi, c, i, qwc, start, h))
								if err != nil {
									log.Fatalf("Failed to write line: %v", err)
								}
								lineCount++
							}
						}
					}
				}
			}
		}
	}

	log.Printf("Wrote %d lines to %s", lineCount, outFile)
}

func fnv64words(b []byte) uint64 {
	h := uint64(0xcbf29ce484222325)
	for i := 0; i < len(b); i += 8 {
		w := binary.LittleEndian.Uint64(b[i:])
		h ^= w
		h *= 0x100000001b3
	}
	return h
}
