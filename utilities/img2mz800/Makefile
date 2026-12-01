PYTHON := .venv/bin/python
BUILD := build

.PHONY: all test clean

all: $(BUILD)/image_loader.mzf $(BUILD)/colourbars.mzt

$(BUILD)/image_loader.mzf: loader/image_loader.asm | $(BUILD)
	sjasmplus --nologo --lst=$(BUILD)/image_loader.lst $<

$(BUILD)/colourbars.mzf $(BUILD)/colourbars.png: mz800img/*.py | $(BUILD)
	$(PYTHON) -m mz800img.testpattern -o $(BUILD)/colourbars.mzf --preview $(BUILD)/colourbars.png

# MZT is MZF files back to back: loader first, then the image it reads.
$(BUILD)/colourbars.mzt: $(BUILD)/image_loader.mzf $(BUILD)/colourbars.mzf
	cat $^ > $@

$(BUILD):
	mkdir -p $@

test:
	.venv/bin/pytest -q

clean:
	rm -rf $(BUILD)
