package main

import (
	"fmt"
	"log"
	"os"
	"path/filepath"
	"strings"

	"github.com/mogaika/god_of_war_browser/pack"
	file_wad "github.com/mogaika/god_of_war_browser/pack/wad"
	file_mdl "github.com/mogaika/god_of_war_browser/pack/wad/mdl"
	"github.com/mogaika/god_of_war_browser/vfs"
	"github.com/qmuntal/gltf"
)

func mdlDump(rootfs vfs.Directory, outDir string) {
	names, err := rootfs.List()
	if err != nil {
		log.Printf("Error listing rootfs: %v", err)
		return
	}

	modelCount := 0
	wadCount := 0
	tsvLines := []string{}

	for _, fname := range names {
		if strings.ToUpper(filepath.Ext(fname)) != ".WAD" {
			continue
		}

		data, err := pack.GetInstanceHandler(rootfs, fname)
		if err != nil {
			log.Printf("Error getting instance handler for %s: %v", fname, err)
			continue
		}

		w, ok := data.(*file_wad.Wad)
		if !ok {
			log.Printf("Error casting to Wad for %s", fname)
			continue
		}

		wadCount++

		for _, node := range w.Nodes {
			inst, _, err := w.GetInstanceFromNode(node.Id)
			if err != nil {
				log.Printf("Error getting instance from node %d in %s: %v", node.Id, fname, err)
				continue
			}

			if m, ok := inst.(*file_mdl.Model); ok {
				func() {
					defer func() {
						if r := recover(); r != nil {
							log.Printf("Panic while processing model: %v", r)
						}
					}()

					rsrc := &file_wad.WadNodeRsrc{Node: node, Wad: w, Tag: node.Tag}
					doc, err := m.ExportGLTFDefault(rsrc)
					if err != nil {
						log.Printf("Error exporting GLTF for model %s in %s: %v", node.Tag.Name, fname, err)
						return
					}

					wadName := strings.TrimSuffix(fname, filepath.Ext(fname))
					outDirWad := filepath.Join(outDir, wadName)
					err = os.MkdirAll(outDirWad, 0755)
					if err != nil {
						log.Printf("Error creating directory %s: %v", outDirWad, err)
						return
					}

					safeNodeName := ""
					for _, c := range node.Tag.Name {
						if (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-' {
							safeNodeName += string(c)
						} else {
							safeNodeName += "_"
						}
					}

					outFile := filepath.Join(outDirWad, safeNodeName+".glb")
					if _, err := os.Stat(outFile); err == nil {
						return
					}

					err = gltf.SaveBinary(doc, outFile)
					if err != nil {
						log.Printf("Error saving GLB file %s: %v", outFile, err)
						return
					}

					tsvLines = append(tsvLines, fmt.Sprintf("%s\t%s\t%s", wadName, node.Tag.Name, outFile))
					modelCount++
				}()
			}
		}
	}

	if len(tsvLines) > 0 {
		tsvContent := strings.Join(tsvLines, "\n") + "\n"
		err = os.WriteFile(filepath.Join(outDir, "modelos.tsv"), []byte(tsvContent), 0644)
		if err != nil {
			log.Printf("Error writing modelos.tsv: %v", err)
		}
	}

	log.Printf("Exported %d models from %d WADs", modelCount, wadCount)
}

