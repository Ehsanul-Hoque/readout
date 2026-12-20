package dev.ehsanfahad.readout.data

import dev.ehsanfahad.readout.data.SampleDocuments.COUNT
import dev.ehsanfahad.readout.data.SampleDocuments.PARAGRAPHS
import dev.ehsanfahad.readout.data.SampleDocuments.PLAN
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SampleDocumentsTest {
    @Test
    fun everyParagraphStaysAChunkOfItsOwn() {
        // The server merges a paragraph under 200 spoken characters into its neighbour and splits one over 800.
        // Text preparation changes a paragraph's length: removing Markdown and reading a link as its domain
        // name shorten it, spelling out numbers lengthens it. So the written length keeps a margin on both sides.
        PARAGRAPHS.forEach { assertTrue(it, it.length in 220..500) }
    }

    @Test
    fun samplesAreParagraphsSeparatedByBlankLines() {
        assertEquals(PLAN[1].joinToString("\n\n") { PARAGRAPHS[it] }, SampleDocuments.text(2))
    }

    @Test
    fun eachSampleSharesAParagraphWithAnEarlierOneAndAddsANewOne() {
        val seen = PLAN.first().toMutableSet()
        for (sample in PLAN.drop(1)) {
            assertTrue("$sample shares nothing", sample.any { it in seen })
            assertTrue("$sample adds nothing", sample.any { it !in seen })
            seen += sample
        }
        assertEquals(PARAGRAPHS.indices.toSet(), seen)
    }

    @Test
    fun theNextSampleWrapsFromTheLastToTheFirst() {
        assertEquals(2, SampleDocuments.next(1))
        assertEquals(1, SampleDocuments.next(COUNT))
    }

    @Test
    fun onlyTheExactTextOfASampleIsThatSample() {
        assertEquals(3, SampleDocuments.numberOf(SampleDocuments.text(3)))
        assertEquals(COUNT, SampleDocuments.numberOf(SampleDocuments.text(COUNT)))
        assertNull(SampleDocuments.numberOf(SampleDocuments.text(3) + " Edited."))
        assertNull(SampleDocuments.numberOf(""))
    }
}
