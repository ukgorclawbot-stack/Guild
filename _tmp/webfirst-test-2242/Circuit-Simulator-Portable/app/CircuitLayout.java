import java.awt.*;

class CircuitLayout implements LayoutManager {
    public CircuitLayout() {}
    public void addLayoutComponent(String name, Component c) {}
    public void removeLayoutComponent(Component c) {}
    public Dimension preferredLayoutSize(Container target) {
	return new Dimension(500, 500);
    }
    public Dimension minimumLayoutSize(Container target) {
	return new Dimension(100,100);
    }
    public void layoutContainer(Container target) {
	Insets insets = target.insets();
	int targetw = target.size().width - insets.left - insets.right;
	int targeth = target.size().height - (insets.top+insets.bottom);
	int leftSidebarWidth = 0;
	int firstControlIndex = 1;
	if (target.getComponentCount() > 1) {
	    Component side = target.getComponent(1);
	    if ("librarySidebar".equals(side.getName()) && side.isVisible()) {
		Dimension sd = side.getPreferredSize();
		leftSidebarWidth = sd.width;
		side.move(insets.left, insets.top);
		side.resize(leftSidebarWidth, targeth);
		firstControlIndex = 2;
	    }
	}
	int innerw = targetw - leftSidebarWidth;
	if (innerw < 1)
	    innerw = 1;
	int cw = innerw * 8 / 10;
	target.getComponent(0).move(insets.left + leftSidebarWidth, insets.top);
	target.getComponent(0).resize(cw, targeth);
	int barwidth = innerw - cw;
	cw += insets.left + leftSidebarWidth;
	int i;
	int h = insets.top;
	for (i = firstControlIndex; i < target.getComponentCount(); i++) {
	    Component m = target.getComponent(i);
	    if (m.isVisible()) {
		Dimension d = m.getPreferredSize();
		if (m instanceof Scrollbar)
		    d.width = barwidth;
		if (m instanceof Choice && d.width > barwidth)
		    d.width = barwidth;
		if (m instanceof Label) {
		    h += d.height/5;
		    d.width = barwidth;
		}
		m.move(cw, h);
		m.resize(d.width, d.height);
		h += d.height;
	    }
	}
    }
};
