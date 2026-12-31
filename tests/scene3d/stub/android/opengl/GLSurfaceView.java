package android.opengl;
import javax.microedition.khronos.egl.*; import javax.microedition.khronos.opengles.GL10;
public class GLSurfaceView {
  public interface Renderer { void onSurfaceCreated(GL10 g, EGLConfig c); void onSurfaceChanged(GL10 g, int w, int h); void onDrawFrame(GL10 g); }
  public interface EGLContextFactory { EGLContext createContext(EGL10 e, EGLDisplay d, EGLConfig c); void destroyContext(EGL10 e, EGLDisplay d, EGLContext x); }
  public interface EGLConfigChooser { EGLConfig chooseConfig(EGL10 e, EGLDisplay d); }
}
